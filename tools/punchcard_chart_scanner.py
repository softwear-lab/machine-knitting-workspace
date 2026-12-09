#!/usr/bin/env python3
"""
CLI wrapper around the Softwear Lab Punchcard Scanner web app
(https://github.com/softwear-lab/punchcard-scanner).

Runs the exact same browser computer-vision pipeline as punchcard-scanner:
  1. Optional Coons-patch curved-edge rectification (--unwarp-curved) for wavy lace, cloth, or curved book pages
  2. Auto-detect corners & grid dimensions (columns x rows)
  3. Auto-adjust sliders by default (Threshold + Sampling Width / Sensitivity / Coverage + Margin)
  4. Optional Auto-Enhance Contrast (--auto-enhance, OFF by default), Invert Polarity (--invert),
     and Output Polarity Flip (--flip-output)
  5. Exports the exact 1-to-1 pixel binary PNG (1 pixel per cell) plus a side-by-side preview screenshot.

Usage:
  python3 tools/punchcard_chart_scanner.py --image photo.jpg --type filet
  python3 tools/punchcard_chart_scanner.py --image lace.png --type filet --invert --unwarp-curved
  python3 tools/punchcard_chart_scanner.py --image lace.png --type filet --invert --unwarp-curved --flip-output
  python3 tools/punchcard_chart_scanner.py --image photo.jpg --type cross_stitch --auto-enhance
  python3 tools/punchcard_chart_scanner.py --image card.jpg --type punchcard --out card_24x60.png
"""

import argparse
import http.server
import json
import socketserver
import subprocess
import sys
import tempfile
import threading
from pathlib import Path


PUNCHCARD_SCANNER_REPO = "https://github.com/softwear-lab/punchcard-scanner.git"

TYPE_ALIASES = {
    "punchcard": "punchcard",
    "punch": "punchcard",
    "punch_card": "punchcard",
    "punch-card": "punchcard",
    "cross_stitch": "cross_stitch",
    "cross-stitch": "cross_stitch",
    "cross stitch": "cross_stitch",
    "crossstitch": "cross_stitch",
    "cross": "cross_stitch",
    "filet": "filet",
    "crochet_filet": "filet",
    "crochet-filet": "filet",
    "crochet filet": "filet",
}


def normalize_type(raw: str) -> str:
    key = raw.strip().lower()
    if key in TYPE_ALIASES:
        return TYPE_ALIASES[key]
    raise ValueError(
        f"Unsupported pattern type {raw!r}. Expected one of: punchcard, cross_stitch, filet."
    )


def resolve_app_dir(explicit_dir: str | None) -> Path:
    script_dir = Path(__file__).resolve().parent
    candidates = []
    if explicit_dir:
        candidates.append(Path(explicit_dir))
    candidates.extend([
        Path("/home/antigravity/softwear-lab/punchcard-scanner"),
        script_dir / "punchcard-scanner",
        script_dir.parent / "punchcard-scanner",
        script_dir.parent / ".agents/skills/punchcard-chart-scanner/assets",
        Path.cwd(),
    ])
    for cand in candidates:
        if (cand / "index.html").is_file() and (cand / "app.js").is_file():
            return cand.resolve()

    # Auto-clone softwear-lab/punchcard-scanner into tools/punchcard-scanner if missing
    clone_target = script_dir / "punchcard-scanner"
    if not clone_target.exists():
        res = subprocess.run(
            ["git", "clone", "--depth", "1", "-q", PUNCHCARD_SCANNER_REPO, str(clone_target)],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and (clone_target / "index.html").is_file():
            return clone_target.resolve()

    raise FileNotFoundError(
        "Could not locate punchcard-scanner assets (index.html + app.js). "
        "Clone https://github.com/softwear-lab/punchcard-scanner into tools/punchcard-scanner "
        "or pass --app-dir."
    )


def _median_1d(arr, k: int):
    import numpy as np

    pad = k // 2
    padded = np.pad(arr, pad, mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, k)
    return np.median(windows, axis=-1)


def _smooth_1d(arr, k: int):
    import numpy as np

    pad = k // 2
    padded = np.pad(arr, pad, mode="edge")
    kernel = np.ones(k, dtype=np.float64) / k
    return np.convolve(padded, kernel, mode="valid")[: len(arr)]


def _bilinear_sample_rgb(arr, map_y, map_x):
    import numpy as np

    h, w, _ = arr.shape
    x0 = np.floor(map_x).astype(np.int32)
    y0 = np.floor(map_y).astype(np.int32)
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    x0 = np.clip(x0, 0, w - 1)
    y0 = np.clip(y0, 0, h - 1)

    tx = np.clip(map_x - x0, 0.0, 1.0)[..., None]
    ty = np.clip(map_y - y0, 0.0, 1.0)[..., None]

    c00 = arr[y0, x0]
    c10 = arr[y0, x1]
    c01 = arr[y1, x0]
    c11 = arr[y1, x1]

    top = c00 * (1.0 - tx) + c10 * tx
    bot = c01 * (1.0 - tx) + c11 * tx
    out = top * (1.0 - ty) + bot * ty
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def _otsu_threshold_u8(gray) -> int:
    import numpy as np

    hist, _ = np.histogram(gray, bins=256, range=(0, 256))
    hist = hist.astype(np.float64)
    total = hist.sum()
    if total <= 0:
        return 128
    sum_all = float(np.dot(np.arange(256), hist))
    w_b = 0.0
    sum_b = 0.0
    best_var = -1.0
    best_t = 128
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best_var:
            best_var = var
            best_t = t
    return int(best_t)


def _estimate_pitch_autocorr(patch, axis: int) -> tuple[float | None, float]:
    """Estimate periodic cell pitch along `axis` via 1D FFT autocorrelation.

    Returns (pitch_px, peak_prominence_ratio). Returns (None, 0.0) if no clean
    periodic peak is found (e.g., gridless patterns).
    """
    import numpy as np

    p = patch.astype(np.float64)
    p = p - p.mean(axis=axis, keepdims=True)
    length = p.shape[axis]
    if length < 32:
        return None, 0.0
    nfft = 1 << (2 * length - 1).bit_length()
    spec = np.fft.rfft(p, n=nfft, axis=axis)
    ac = np.fft.irfft(spec * np.conj(spec), n=nfft, axis=axis)
    ac_mean = ac.mean(axis=1 - axis)
    if ac_mean[0] <= 1e-9:
        return None, 0.0
    ac_norm = ac_mean / ac_mean[0]

    max_lag = min(length // 4, 120)
    min_lag = 5
    if max_lag <= min_lag + 2:
        return None, 0.0

    # Find first strong local maximum above lag >= min_lag
    window = ac_norm[min_lag:max_lag]
    # Look for local maxima that are well separated from the zero-lag lobe
    best_lag = None
    best_val = -1.0
    for idx in range(1, len(window) - 1):
        val = window[idx]
        if val > window[idx - 1] and val >= window[idx + 1] and val > 0.12:
            if val > best_val:
                best_val = val
                best_lag = min_lag + idx
            # Prefer fundamental period: stop searching once past 1.8x the first strong peak
            if best_lag is not None and (min_lag + idx) > best_lag * 1.8:
                break

    if best_lag is None:
        return None, 0.0

    # Parabolic sub-pixel refinement
    y0, y1, y2 = ac_norm[best_lag - 1], ac_norm[best_lag], ac_norm[best_lag + 1]
    denom = y0 - 2.0 * y1 + y2
    delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
    delta = float(np.clip(delta, -0.5, 0.5))
    return float(best_lag + delta), float(best_val)


def unwarp_curved_chart(
    image_path: Path,
    padded_out: Path,
    raw_unwarped_out: Path | None = None,
    invert_hint: bool | None = None,
    pad: int = 40,
) -> dict:
    """Rectify a chart or physical lace photo with curved/bowed outer edges via a Coons patch.

    Uses pure Pillow + NumPy (no OpenCV/SciPy required):
      1. Auto-detects light-on-dark vs. dark-on-light outer boundary contrast.
      2. Strips thin opposite-polarity scanner border lines along the outer 0..4% edge.
      3. Traces & robustly smooths all 4 curved boundaries (Top, Bottom, Left, Right).
      4. Rectifies the interior with a Coons patch into a crisp rectangular image.
      5. Pads the rectified image with a uniform background border so Punchcard Scanner
         can place its 4 corner pins directly on the exact rectified rectangle.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    im = Image.open(image_path).convert("RGB")
    arr = np.array(im, dtype=np.float32)
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    h, w = gray.shape

    # Sample outer 1.5%..4% ring to estimate background luminance (ignoring 0..1.5% scanner borders)
    m0y, m1y = max(2, int(h * 0.015)), max(6, int(h * 0.04))
    m0x, m1x = max(2, int(w * 0.015)), max(6, int(w * 0.04))
    ring = np.concatenate([
        gray[m0y:m1y, :].ravel(),
        gray[h - m1y : h - m0y, :].ravel(),
        gray[:, m0x:m1x].ravel(),
        gray[:, w - m1x : w - m0x].ravel(),
    ])
    bg_med = float(np.median(ring))
    p10 = float(np.percentile(gray, 10))
    p90 = float(np.percentile(gray, 90))
    light_on_dark = (
        bool(invert_hint)
        if invert_hint is not None
        else (abs(bg_med - p10) < abs(bg_med - p90))
    )

    # Strip thin opposite-polarity scanner border lines right at the image frame edge
    y_lo, y_hi = 0, h - 1
    x_lo, x_hi = 0, w - 1
    max_strip_y = int(h * 0.04)
    max_strip_x = int(w * 0.04)
    if light_on_dark:
        bg_true = float(np.percentile(ring, 25))
        while y_lo < max_strip_y and gray[y_lo].mean() > bg_true + 14:
            y_lo += 1
        while y_hi > h - 1 - max_strip_y and gray[y_hi].mean() > bg_true + 14:
            y_hi -= 1
        while x_lo < max_strip_x and gray[:, x_lo].mean() > bg_true + 14:
            x_lo += 1
        while x_hi > w - 1 - max_strip_x and gray[:, x_hi].mean() > bg_true + 14:
            x_hi -= 1
    else:
        bg_true = float(np.percentile(ring, 75))
        while y_lo < max_strip_y and gray[y_lo].mean() < bg_true - 14:
            y_lo += 1
        while y_hi > h - 1 - max_strip_y and gray[y_hi].mean() < bg_true - 14:
            y_hi -= 1
        while x_lo < max_strip_x and gray[:, x_lo].mean() < bg_true - 14:
            x_lo += 1
        while x_hi > w - 1 - max_strip_x and gray[:, x_hi].mean() < bg_true - 14:
            x_hi -= 1

    # Foreground mask against outer background
    if light_on_dark:
        fg_thresh = bg_true + (p90 - bg_true) * 0.32
        fg = gray > fg_thresh
    else:
        fg_thresh = bg_true - (bg_true - p10) * 0.32
        fg = gray < fg_thresh

    fg[:y_lo, :] = False
    fg[y_hi + 1 :, :] = False
    fg[:, :x_lo] = False
    fg[:, x_hi + 1 :] = False

    # Morphological closing at 1/4 scale via Pillow MaxFilter + MinFilter to bridge lace holes
    sw, sh = max(64, w // 4), max(64, h // 4)
    fg_small = Image.fromarray((fg.astype(np.uint8) * 255)).resize((sw, sh), Image.NEAREST)
    closed_small = fg_small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    cmask = np.array(closed_small.resize((w, h), Image.NEAREST)) > 127
    fg_clean = fg & cmask

    # Coarse bounding span of the chart
    col_cov = fg_clean.mean(axis=0)
    row_cov = fg_clean.mean(axis=1)
    valid_cols = np.where(col_cov > 0.05)[0]
    valid_rows = np.where(row_cov > 0.05)[0]
    if len(valid_cols) < 16 or len(valid_rows) < 16:
        raise RuntimeError("Could not detect curved chart silhouette against background.")

    bx0, bx1 = int(valid_cols[0]), int(valid_cols[-1])
    by0, by1 = int(valid_rows[0]), int(valid_rows[-1])
    span_x = bx1 - bx0
    span_y = by1 - by0

    # Sample top & bottom curved edges using 5px-wide strip averages (immune to single-pixel specks)
    n_samples = 200
    inset_x = max(6, int(span_x * 0.02))
    xs_sample = np.linspace(bx0 + inset_x, bx1 - inset_x, n_samples)
    y_top = np.empty(n_samples, dtype=np.float64)
    y_bot = np.empty(n_samples, dtype=np.float64)
    for i, x in enumerate(xs_sample):
        xi = int(round(x))
        col_prof = gray[y_lo : y_hi + 1, max(0, xi - 2) : min(w, xi + 3)].mean(axis=1)
        mask_1d = (col_prof > fg_thresh) if light_on_dark else (col_prof < fg_thresh)
        idxs = np.where(mask_1d)[0]
        if len(idxs):
            y_top[i] = y_lo + idxs[0]
            y_bot[i] = y_lo + idxs[-1]
        else:
            y_top[i] = by0
            y_bot[i] = by1

    y_top_s = _smooth_1d(_median_1d(y_top, 11), 11)
    y_bot_s = _smooth_1d(_median_1d(y_bot, 11), 11)

    # Sample left & right curved edges using 5px-tall strip averages
    inset_y = max(6, int(span_y * 0.02))
    ys_sample = np.linspace(
        float(np.percentile(y_top_s, 5)) + inset_y,
        float(np.percentile(y_bot_s, 95)) - inset_y,
        n_samples,
    )
    x_left = np.empty(n_samples, dtype=np.float64)
    x_right = np.empty(n_samples, dtype=np.float64)
    for i, y in enumerate(ys_sample):
        yi = int(round(y))
        row_prof = gray[max(0, yi - 2) : min(h, yi + 3), x_lo : x_hi + 1].mean(axis=0)
        mask_1d = (row_prof > fg_thresh) if light_on_dark else (row_prof < fg_thresh)
        idxs = np.where(mask_1d)[0]
        if len(idxs):
            x_left[i] = x_lo + idxs[0]
            x_right[i] = x_lo + idxs[-1]
        else:
            x_left[i] = bx0
            x_right[i] = bx1

    x_left_s = _smooth_1d(_median_1d(x_left, 11), 11)
    x_right_s = _smooth_1d(_median_1d(x_right, 11), 11)

    # Measure edge bow (max deviation from straight chord connecting endpoints)
    def _edge_bow(vals):
        chord = np.linspace(vals[0], vals[-1], len(vals))
        return round(float(np.max(np.abs(vals - chord))), 1)

    edge_bow = {
        "top_px": _edge_bow(y_top_s),
        "bottom_px": _edge_bow(y_bot_s),
        "left_px": _edge_bow(x_left_s),
        "right_px": _edge_bow(x_right_s),
    }

    # Corner intersections of the 4 smoothed boundary curves
    p00 = np.array([float(x_left_s[0]), float(np.interp(x_left_s[0], xs_sample, y_top_s))])
    p10 = np.array([float(x_right_s[0]), float(np.interp(x_right_s[0], xs_sample, y_top_s))])
    p01 = np.array([float(x_left_s[-1]), float(np.interp(x_left_s[-1], xs_sample, y_bot_s))])
    p11 = np.array([float(x_right_s[-1]), float(np.interp(x_right_s[-1], xs_sample, y_bot_s))])

    # Preserve aspect ratio of the rectified chart
    avg_w = 0.5 * ((p10[0] - p00[0]) + (p11[0] - p01[0]))
    avg_h = 0.5 * ((p01[1] - p00[1]) + (p11[1] - p10[1]))
    out_w = max(200, int(round(avg_w)))
    out_h = max(200, int(round(avg_h)))

    u = np.linspace(0.0, 1.0, out_w)
    v = np.linspace(0.0, 1.0, out_h)

    x_t = p00[0] * (1.0 - u) + p10[0] * u
    y_t = np.interp(x_t, xs_sample, y_top_s)
    y_t = y_t + (p00[1] - y_t[0]) * (1.0 - u) + (p10[1] - y_t[-1]) * u

    x_b = p01[0] * (1.0 - u) + p11[0] * u
    y_b = np.interp(x_b, xs_sample, y_bot_s)
    y_b = y_b + (p01[1] - y_b[0]) * (1.0 - u) + (p11[1] - y_b[-1]) * u

    y_l = p00[1] * (1.0 - v) + p01[1] * v
    x_l = np.interp(y_l, ys_sample, x_left_s)
    x_l = x_l + (p00[0] - x_l[0]) * (1.0 - v) + (p01[0] - x_l[-1]) * v

    y_r = p10[1] * (1.0 - v) + p11[1] * v
    x_r = np.interp(y_r, ys_sample, x_right_s)
    x_r = x_r + (p10[0] - x_r[0]) * (1.0 - v) + (p11[0] - x_r[-1]) * v

    uu, vv = np.meshgrid(u, v)
    map_x = (
        (1.0 - vv) * x_t[None, :]
        + vv * x_b[None, :]
        + (1.0 - uu) * x_l[:, None]
        + uu * x_r[:, None]
        - (
            (1.0 - uu) * (1.0 - vv) * p00[0]
            + uu * (1.0 - vv) * p10[0]
            + (1.0 - uu) * vv * p01[0]
            + uu * vv * p11[0]
        )
    )
    map_y = (
        (1.0 - vv) * y_t[None, :]
        + vv * y_b[None, :]
        + (1.0 - uu) * y_l[:, None]
        + uu * y_r[:, None]
        - (
            (1.0 - uu) * (1.0 - vv) * p00[1]
            + uu * (1.0 - vv) * p10[1]
            + (1.0 - uu) * vv * p01[1]
            + uu * vv * p11[1]
        )
    )

    rect_rgb = _bilinear_sample_rgb(arr, map_y, map_x)
    rect_gray = (
        0.299 * rect_rgb[:, :, 0]
        + 0.587 * rect_rgb[:, :, 1]
        + 0.114 * rect_rgb[:, :, 2]
    ).astype(np.float32)

    if raw_unwarped_out is not None:
        raw_unwarped_out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(rect_rgb).save(raw_unwarped_out)

    # Pad rectified image with uniform background color matching the source background
    bg_fill = int(np.clip(round(bg_true), 0, 255))
    padded = np.full((out_h + 2 * pad, out_w + 2 * pad, 3), bg_fill, dtype=np.uint8)
    padded[pad : pad + out_h, pad : pad + out_w] = rect_rgb
    padded_out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(padded).save(padded_out)

    # Estimate exact grid dimensions on the straightened border strips via 1D autocorrelation
    band_h = max(24, int(out_h * 0.10))
    band_w = max(24, int(out_w * 0.10))
    px_top, c_top = _estimate_pitch_autocorr(rect_gray[8 : 8 + band_h, :], axis=1)
    px_bot, c_bot = _estimate_pitch_autocorr(rect_gray[out_h - 8 - band_h : out_h - 8, :], axis=1)
    py_left, c_left = _estimate_pitch_autocorr(rect_gray[:, 8 : 8 + band_w], axis=0)
    py_right, c_right = _estimate_pitch_autocorr(rect_gray[:, out_w - 8 - band_w : out_w - 8], axis=0)

    px_vals = [(p, c) for p, c in ((px_top, c_top), (px_bot, c_bot)) if p is not None]
    py_vals = [(p, c) for p, c in ((py_left, c_left), (py_right, c_right)) if p is not None]

    est_cols = None
    if px_vals:
        px = sum(p * c for p, c in px_vals) / sum(c for _, c in px_vals)
        est_cols = max(2, min(200, int(round(out_w / px))))

    est_rows = None
    if py_vals:
        py = sum(p * c for p, c in py_vals) / sum(c for _, c in py_vals)
        est_rows = max(2, min(500, int(round(out_h / py))))

    # Data-driven Otsu luminance + bimodal full-cell coverage for filet patterns
    otsu_threshold = _otsu_threshold_u8(rect_gray)
    est_filet_coverage = None
    if est_cols and est_rows:
        margin = 0.05
        fills = []
        for r in range(est_rows):
            y0 = int(round((r + margin) / est_rows * out_h))
            y1 = max(y0 + 1, int(round((r + 1.0 - margin) / est_rows * out_h)))
            for c in range(est_cols):
                x0 = int(round((c + margin) / est_cols * out_w))
                x1 = max(x0 + 1, int(round((c + 1.0 - margin) / est_cols * out_w)))
                patch = rect_gray[y0:y1, x0:x1]
                frac = (
                    float((patch > otsu_threshold).mean())
                    if light_on_dark
                    else float((patch < otsu_threshold).mean())
                )
                fills.append(frac * 100.0)
        fhist, _ = np.histogram(fills, bins=101, range=(0, 101))
        fhist = fhist.astype(np.float64)
        ftot = fhist.sum()
        fsum = float(np.dot(np.arange(101), fhist))
        best_v = -1.0
        best_cov = 65
        for t in range(15, 86):
            w_b = fhist[: t + 1].sum()
            w_f = ftot - w_b
            if w_b == 0 or w_f == 0:
                continue
            m_b = float(np.dot(np.arange(t + 1), fhist[: t + 1])) / w_b
            m_f = (fsum - float(np.dot(np.arange(t + 1), fhist[: t + 1]))) / w_f
            v = w_b * w_f * (m_b - m_f) ** 2
            if v > best_v:
                best_v = v
                best_cov = t
        # Slight +4% margin above valley reduces stray pixels on open mesh threads
        est_filet_coverage = int(min(85, max(15, best_cov + 4)))

    return {
        "rectified_width": out_w,
        "rectified_height": out_h,
        "padded_width": out_w + 2 * pad,
        "padded_height": out_h + 2 * pad,
        "pad_px": pad,
        "light_on_dark_detected": light_on_dark,
        "edge_bow": edge_bow,
        "corners_src_px": {
            "TL": [round(float(p00[0]), 1), round(float(p00[1]), 1)],
            "TR": [round(float(p10[0]), 1), round(float(p10[1]), 1)],
            "BL": [round(float(p01[0]), 1), round(float(p01[1]), 1)],
            "BR": [round(float(p11[0]), 1), round(float(p11[1]), 1)],
        },
        "est_cols": est_cols,
        "est_rows": est_rows,
        "otsu_threshold": otsu_threshold,
        "est_filet_coverage": est_filet_coverage,
        "raw_unwarped_png": str(raw_unwarped_out) if raw_unwarped_out else None,
    }


def drag_corner_pins_to_rect(page, img_w: int, img_h: int, targets_img: list[tuple[float, float]]):
    """Drag Punchcard Scanner's 4 rendered corner handles (TL, TR, BL, BR) to exact image coordinates."""
    handles = page.evaluate(
        """() => {
            const c = document.getElementById('canvas-digitizer-source');
            const ctx = c.getContext('2d');
            const img = ctx.getImageData(0, 0, c.width, c.height).data;
            const W = c.width, H = c.height;
            const mask = new Uint8Array(W * H);
            for (let y = 0; y < H; y++) {
                for (let x = 0; x < W; x++) {
                    const i = (y * W + x) * 4;
                    const r = img[i], g = img[i + 1], b = img[i + 2];
                    // Electric Blossom theme (#c81e6c light / #f472b6 dark) or legacy blue (#0969da / #38bdf8)
                    const isBlossomLight = (Math.abs(r - 200) <= 22 && Math.abs(g - 30) <= 22 && Math.abs(b - 108) <= 22);
                    const isBlossomDark = (Math.abs(r - 244) <= 22 && Math.abs(g - 114) <= 22 && Math.abs(b - 182) <= 22);
                    const isBlueLight = (r < 25 && g >= 85 && g <= 125 && b >= 200);
                    const isBlueDark = (r >= 40 && r <= 75 && g >= 175 && g <= 205 && b >= 235);
                    if (isBlossomLight || isBlossomDark || isBlueLight || isBlueDark) {
                        mask[y * W + x] = 1;
                    }
                }
            }
            const visited = new Uint8Array(W * H);
            const blobs = [];
            const stack = [];
            for (let y = 0; y < H; y++) {
                for (let x = 0; x < W; x++) {
                    const idx = y * W + x;
                    if (!mask[idx] || visited[idx]) continue;
                    visited[idx] = 1;
                    stack.length = 0;
                    stack.push(idx);
                    let sx = 0, sy = 0, n = 0;
                    while (stack.length) {
                        const cur = stack.pop();
                        const cx = cur % W, cy = (cur - cx) / W;
                        sx += cx; sy += cy; n++;
                        const nbrs = [
                            cx > 0 ? cur - 1 : -1,
                            cx + 1 < W ? cur + 1 : -1,
                            cy > 0 ? cur - W : -1,
                            cy + 1 < H ? cur + W : -1,
                        ];
                        for (const nb of nbrs) {
                            if (nb >= 0 && mask[nb] && !visited[nb]) {
                                visited[nb] = 1;
                                stack.push(nb);
                            }
                        }
                    }
                    if (n >= 40) blobs.push({ x: sx / n, y: sy / n, n });
                }
            }
            if (blobs.length < 4) return [null, null, null, null];
            blobs.sort((a, b) => b.n - a.n);
            const top4 = blobs.slice(0, 4);
            top4.sort((a, b) => a.y - b.y);
            const topRow = top4.slice(0, 2).sort((a, b) => a.x - b.x);
            const botRow = top4.slice(2, 4).sort((a, b) => a.x - b.x);
            return [topRow[0], topRow[1], botRow[0], botRow[1]];
        }"""
    )
    box = page.locator("#canvas-digitizer-source").bounding_box()
    csize = page.evaluate(
        """() => {
            const c = document.getElementById('canvas-digitizer-source');
            return { w: c.width, h: c.height };
        }"""
    )
    if not box or not csize:
        return

    for h_pt, (tx_img, ty_img) in zip(handles, targets_img):
        if h_pt is None:
            continue
        sx = box["x"] + (h_pt["x"] / csize["w"]) * box["width"]
        sy = box["y"] + (h_pt["y"] / csize["h"]) * box["height"]
        tx = box["x"] + (tx_img / float(img_w)) * box["width"]
        ty = box["y"] + (ty_img / float(img_h)) * box["height"]
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move(tx, ty, steps=5)
        page.mouse.up()


def flip_png_polarity(png_path: Path):
    """Bitwise-flip a 1-bit B&W PNG (0 <-> 255) in place, preserving alpha."""
    import numpy as np
    from PIL import Image

    im = Image.open(png_path)
    arr = np.array(im)
    if arr.ndim == 2:
        arr = 255 - arr
    elif arr.shape[2] == 4:
        arr[:, :, :3] = 255 - arr[:, :, :3]
    else:
        arr = 255 - arr
    Image.fromarray(arr, mode=im.mode).save(png_path)


def flip_preview_canvas_polarity(page):
    """Invert pure black/white stitch pixels on #canvas-digitizer-preview while keeping subtle gridlines."""
    page.evaluate(
        """() => {
            const c = document.getElementById('canvas-digitizer-preview');
            if (!c || !c.width || !c.height) return;
            const ctx = c.getContext('2d');
            const img = ctx.getImageData(0, 0, c.width, c.height);
            const d = img.data;
            for (let i = 0; i < d.length; i += 4) {
                const r = d[i], g = d[i + 1], b = d[i + 2];
                // Flip pure black/white cells and blend gridlines cleanly
                d[i] = 255 - r;
                d[i + 1] = 255 - g;
                d[i + 2] = 255 - b;
            }
            ctx.putImageData(img, 0, 0);
        }"""
    )


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path):
    def handler_factory(*args, **kwargs):
        return QuietHandler(*args, directory=str(directory), **kwargs)

    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler_factory)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def set_slider_value(page, selector: str, value: int):
    page.evaluate(
        """([sel, val]) => {
            const el = document.querySelector(sel);
            if (!el) return;
            el.value = String(val);
            el.dispatchEvent(new Event('input', { bubbles: true }));
        }""",
        [selector, int(value)],
    )


def run_scan(args) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is required. Install with: pip install playwright && playwright install chromium"
        ) from exc

    image_path = Path(args.image).expanduser().resolve()
    if not image_path.is_file():
        raise FileNotFoundError(f"Input image not found: {image_path}")

    pattern_type = normalize_type(args.type)
    app_dir = resolve_app_dir(args.app_dir)

    # Optional Step 0: Coons-patch curved-edge rectification
    unwarp_info = None
    tmp_dir_obj = None
    scan_input_path = image_path
    effective_invert = bool(args.invert)

    if args.unwarp_curved:
        tmp_dir_obj = tempfile.TemporaryDirectory(prefix="punchcard_unwarp_")
        tmp_padded = Path(tmp_dir_obj.name) / f"{image_path.stem}_unwarped_padded.png"
        raw_unwarp_path = Path(args.save_unwarped).expanduser().resolve() if args.save_unwarped else None
        unwarp_info = unwarp_curved_chart(
            image_path=image_path,
            padded_out=tmp_padded,
            raw_unwarped_out=raw_unwarp_path,
            invert_hint=True if args.invert else None,
        )
        scan_input_path = tmp_padded
        if unwarp_info["light_on_dark_detected"] and not args.invert:
            effective_invert = True

    httpd, port = start_static_server(app_dir)
    page_errors = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1440, "height": 960},
                accept_downloads=True,
            )
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle")

            # 1. Select pattern type before upload so auto-detect uses the right strategy
            empty_pill = page.locator(f'.empty-pattern-pill[data-type="{pattern_type}"]')
            if empty_pill.count() > 0 and empty_pill.is_visible():
                empty_pill.click()
            else:
                page.click(f'label.pattern-type-option[data-type="{pattern_type}"]')

            # 2. Configure optional pre-scan flags (Auto-Enhance Contrast is OFF by default)
            if effective_invert or args.auto_enhance:
                page.evaluate(
                    """([inv, enh]) => {
                        const setChk = (id, val) => {
                            const el = document.getElementById(id);
                            if (el && el.checked !== val) {
                                el.checked = val;
                                el.dispatchEvent(new Event('change', { bubbles: true }));
                            }
                        };
                        if (inv) setChk('chk-invert', true);
                        if (enh) setChk('chk-auto-enhance', true);
                    }""",
                    [effective_invert, args.auto_enhance],
                )

            # 3. Upload image -> automatically triggers detectCorners() + estimateGridDimensions() + autoAdjustSliders()
            page.set_input_files("#digitizer-file-input", str(scan_input_path))
            page.wait_for_function(
                """() => {
                    const btn = document.getElementById('btn-download-digitized');
                    const c = document.getElementById('canvas-digitizer-preview');
                    return btn && !btn.disabled && c && c.width > 0 && c.height > 0;
                }""",
                timeout=20000,
            )
            page.wait_for_timeout(350)

            auto_detect_toast = page.inner_text("#toast .toast-message").strip()

            # 3b. If Coons-unwarped, snap the 4 corner pins directly to the exact rectified rectangle
            if unwarp_info is not None:
                pad = unwarp_info["pad_px"]
                rw = unwarp_info["rectified_width"]
                rh = unwarp_info["rectified_height"]
                drag_corner_pins_to_rect(
                    page,
                    unwarp_info["padded_width"],
                    unwarp_info["padded_height"],
                    [(pad, pad), (pad + rw, pad), (pad, pad + rh), (pad + rw, pad + rh)],
                )
                page.wait_for_timeout(200)

            # 4. Grid dimensions: manual overrides > Coons autocorrelation estimate > app auto-detect
            target_cols = args.cols
            target_rows = args.rows
            if unwarp_info is not None:
                if target_cols is None and unwarp_info["est_cols"] is not None:
                    target_cols = unwarp_info["est_cols"]
                if target_rows is None and unwarp_info["est_rows"] is not None:
                    target_rows = unwarp_info["est_rows"]

            if target_cols is not None:
                page.fill("#digi-cols", str(target_cols))
                page.dispatch_event("#digi-cols", "input")
            if target_rows is not None:
                page.fill("#digi-rows", str(target_rows))
                page.dispatch_event("#digi-rows", "input")
            if target_cols is not None or target_rows is not None:
                page.wait_for_timeout(200)

            # Ensure Fine-Tune drawer is expanded before interacting with tuning buttons/sliders
            page.evaluate("""() => {
                const d = document.getElementById('fine-tune-details');
                if (d) d.open = true;
            }""")

            # 5. Auto-Adjust Sliders by default (unless --no-auto-tune)
            auto_tune_toast = None
            if not args.no_auto_tune:
                page.click("#btn-auto-tune")
                page.wait_for_timeout(350)
                auto_tune_toast = page.inner_text("#toast .toast-message").strip()

                # For curved physical filet lace, full-period sampling (margin=5%) + Otsu bimodal
                # coverage prevents phase-beating moire streaks across wavy threads
                if (
                    unwarp_info is not None
                    and pattern_type == "filet"
                    and unwarp_info["est_filet_coverage"] is not None
                ):
                    if args.threshold is None:
                        set_slider_value(page, "#digi-threshold-slider", unwarp_info["otsu_threshold"])
                    if args.coverage is None:
                        set_slider_value(page, "#digi-coverage-slider", unwarp_info["est_filet_coverage"])
                    if args.margin is None:
                        set_slider_value(page, "#digi-margin-slider", 5)
                    page.wait_for_timeout(200)

            # 6. Optional manual slider overrides
            override_applied = False
            if args.threshold is not None:
                set_slider_value(page, "#digi-threshold-slider", args.threshold)
                override_applied = True
            if args.radius is not None and pattern_type == "punchcard":
                set_slider_value(page, "#digi-radius-slider", args.radius)
                override_applied = True
            if args.sensitivity is not None and pattern_type == "cross_stitch":
                set_slider_value(page, "#digi-sensitivity-slider", args.sensitivity)
                override_applied = True
            if args.coverage is not None and pattern_type == "filet":
                set_slider_value(page, "#digi-coverage-slider", args.coverage)
                override_applied = True
            if args.margin is not None and pattern_type in ("cross_stitch", "filet"):
                set_slider_value(page, "#digi-margin-slider", args.margin)
                override_applied = True
            if override_applied:
                page.wait_for_timeout(200)

            cols = int(page.input_value("#digi-cols"))
            rows = int(page.input_value("#digi-rows"))

            sliders = {"threshold": int(page.input_value("#digi-threshold-slider"))}
            if pattern_type == "punchcard":
                sliders["radius_px"] = int(page.input_value("#digi-radius-slider"))
            elif pattern_type == "cross_stitch":
                sliders["sensitivity_pct"] = int(page.input_value("#digi-sensitivity-slider"))
                sliders["margin_pct"] = int(page.input_value("#digi-margin-slider"))
            else:
                sliders["coverage_pct"] = int(page.input_value("#digi-coverage-slider"))
                sliders["margin_pct"] = int(page.input_value("#digi-margin-slider"))

            # 7. Export exact 1-to-1 binary PNG via the app's Download button
            if args.out:
                out_path = Path(args.out).expanduser().resolve()
            else:
                suffix_parts = []
                if args.unwarp_curved:
                    suffix_parts.append("unwarped")
                if args.auto_enhance:
                    suffix_parts.append("enhanced")
                if args.flip_output:
                    suffix_parts.append("flipped")
                suffix = ("_" + "_".join(suffix_parts)) if suffix_parts else ""
                out_path = image_path.parent / f"{image_path.stem}_{cols}x{rows}{suffix}.png"
            out_path.parent.mkdir(parents=True, exist_ok=True)

            with page.expect_download() as dl_info:
                page.click("#btn-download-digitized")
            download = dl_info.value
            download.save_as(str(out_path))

            # Optional output polarity flip (independent of detection polarity)
            if args.flip_output:
                flip_png_polarity(out_path)
                flip_preview_canvas_polarity(page)
                page.wait_for_timeout(100)

            # 8. Save visual side-by-side workspace preview screenshot
            if args.preview:
                preview_path = Path(args.preview).expanduser().resolve()
            else:
                preview_path = out_path.with_name(f"{out_path.stem}_preview.png")
            preview_path.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(preview_path))

            browser.close()
    finally:
        httpd.shutdown()
        if tmp_dir_obj is not None:
            tmp_dir_obj.cleanup()

    result = {
        "image": str(image_path),
        "type": pattern_type,
        "cols": cols,
        "rows": rows,
        "auto_detect_toast": auto_detect_toast,
        "auto_tune_toast": auto_tune_toast,
        "auto_enhance": bool(args.auto_enhance),
        "invert": effective_invert,
        "flip_output": bool(args.flip_output),
        "unwarp_curved": bool(args.unwarp_curved),
        "sliders": sliders,
        "output_png": str(out_path),
        "preview_png": str(preview_path),
        "app_dir_used": str(app_dir),
        "page_errors": page_errors,
    }
    if unwarp_info is not None:
        result["unwarp_details"] = unwarp_info
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Scan a punchcard, cross-stitch, or crochet filet photo into a 1-to-1 binary PNG."
    )
    parser.add_argument("--image", required=True, help="Path to input photo or scan")
    parser.add_argument(
        "--type",
        required=True,
        help="Pattern type: punchcard, cross_stitch, or filet",
    )
    parser.add_argument("--out", help="Output path for the 1-to-1 binary PNG")
    parser.add_argument("--preview", help="Output path for the side-by-side preview screenshot PNG")
    parser.add_argument(
        "--unwarp-curved",
        action="store_true",
        help="Trace curved/bowed outer chart edges and rectify via a Coons patch before scanning "
        "(recommended for physical crochet lace, cloth, or curved book-page photos)",
    )
    parser.add_argument(
        "--save-unwarped",
        help="Optional path to save the Coons-rectified intermediate image when --unwarp-curved is enabled",
    )
    parser.add_argument(
        "--auto-enhance",
        action="store_true",
        help="Enable Auto-Enhance Contrast (OFF by default; useful for dim or heavily shadowed photos)",
    )
    parser.add_argument(
        "--no-auto-tune",
        action="store_true",
        help="Skip Auto-Adjust Sliders (runs automatically by default)",
    )
    parser.add_argument(
        "--invert",
        action="store_true",
        help="Enable Invert Polarity for detection (light marks on dark background)",
    )
    parser.add_argument(
        "--flip-output",
        action="store_true",
        help="Flip final exported 1-bit PNG polarity (0 <-> 255) without changing detection polarity",
    )
    parser.add_argument("--cols", type=int, help="Optional manual Columns override")
    parser.add_argument("--rows", type=int, help="Optional manual Rows override")
    parser.add_argument("--threshold", type=int, help="Optional manual Threshold override (0-255)")
    parser.add_argument("--radius", type=int, help="Optional manual Sampling Width override (punchcard, 1-15)")
    parser.add_argument("--sensitivity", type=int, help="Optional manual Mark Sensitivity override (cross_stitch, 5-60)")
    parser.add_argument("--coverage", type=int, help="Optional manual Fill Coverage override (filet, 15-85)")
    parser.add_argument("--margin", type=int, help="Optional manual Border Inset Margin override (cross_stitch/filet, 0-35)")
    parser.add_argument("--app-dir", help="Optional path to punchcard-scanner directory (index.html + app.js)")

    args = parser.parse_args()
    result = run_scan(args)
    print(json.dumps(result, indent=2))
    if result["page_errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
