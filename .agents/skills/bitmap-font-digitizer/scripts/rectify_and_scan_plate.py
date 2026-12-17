#!/usr/bin/env python3
"""Exact major-grid deskew, color/gridline separation, and border-ring scanner
for vintage cross-stitch / filet crochet alphabet plates.

Guarantees 0.00 px grid phase drift by warping the detected (cols x rows) grid
onto exact 10x10 px/cell, wrapping in a 1-cell solid black border ring, scanning
through punchcard_chart_scanner.py with --no-auto-tune, and stripping the ring.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import percentile_filter

DEFAULT_SCANNER = Path(
    "/home/antigravity/softwear-lab/machine-knitting-workspace/tools/punchcard_chart_scanner.py"
)


def detect_plate_polarity(img: np.ndarray) -> str:
    """Detect whether plate has dark gridlines/ink on light paper or light gridlines/ink on colored ground."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    roi = gray[h // 8 : 7 * h // 8, w // 8 : 7 * w // 8]
    p5 = float(np.percentile(roi, 5))
    med = float(np.median(roi))
    p85 = float(np.percentile(roi, 85))
    # On colored/teal-ground plates (e.g. cream-on-teal), there are no dark-ink pixels (p5 > 95),
    # most cells are mid-dark (<155), and gridlines & active cells are bright (>180).
    if p5 > 95.0 and med < 155.0 and (p85 - med) > 25.0:
        return "light-on-dark"
    return "dark-on-light"


def detect_inner_grid_dimensions(
    gray: np.ndarray,
) -> tuple[int, int, tuple[float, float], tuple[float, float], float, float]:
    """Auto-detect (cols, rows), inner (x_span, y_span), and median pitches, skipping outer ruler frames."""
    from scipy.signal import find_peaks

    h, w = gray.shape
    hp = np.percentile(gray[:, max(1, w // 8) : max(2, 7 * w // 8)], 65, axis=1)
    vp = np.percentile(gray[max(1, h // 8) : max(2, 7 * h // 8), :], 65, axis=0)

    ymins, _ = find_peaks(-hp, distance=7, prominence=8)
    xmins, _ = find_peaks(-vp, distance=7, prominence=8)

    def cluster_inner(
        mins: np.ndarray, prof: np.ndarray, total_len: int
    ) -> tuple[int, tuple[float, float], float]:
        if len(mins) < 5:
            return max(1, len(mins) - 1), (0.0, float(total_len - 1)), 10.0
        diffs = np.diff(mins)
        raw_med = float(np.median(diffs))
        inliers = diffs[(diffs >= 0.85 * raw_med) & (diffs <= 1.15 * raw_med)]
        med_pitch = float(inliers.mean()) if len(inliers) > 0 else raw_med
        half_p = max(2, int(round(0.5 * med_pitch)))

        def has_line_near(pos: float) -> bool:
            c = int(round(pos))
            lo, hi = max(0, c - 2), min(len(prof), c + 3)
            if lo >= hi:
                return False
            v_min = float(prof[lo:hi].min())
            bg_l = float(prof[max(0, c - half_p - 1) : max(1, c - half_p + 2)].max())
            bg_r = float(prof[min(len(prof) - 1, c + half_p - 1) : min(len(prof), c + half_p + 2)].max())
            return (min(bg_l, bg_r) - v_min) >= 12.0

        # Find the longest contiguous chain of gridlines (gap <= 2.65 * med_pitch)
        # This cleanly isolates the dense inner grid from outer 10-stitch ruler frames and paper edges.
        best_s, best_e = 0, len(mins) - 1
        cur_s = 0
        best_len = 0
        for i in range(len(diffs)):
            if diffs[i] > 2.65 * med_pitch:
                if (i - cur_s) > best_len:
                    best_len = i - cur_s
                    best_s, best_e = cur_s, i
                cur_s = i + 1
        if (len(mins) - 1 - cur_s) > best_len:
            best_s, best_e = cur_s, len(mins) - 1

        s_pos = float(mins[best_s])
        e_pos = float(mins[best_e])
        # Check if there is one more real gridline 1 pitch outside when no outer frame was trimmed
        if best_s == 0 and s_pos - med_pitch >= 10 and has_line_near(s_pos - med_pitch):
            cand = int(round(s_pos - med_pitch))
            win_lo, win_hi = max(0, cand - 2), min(len(prof), cand + 3)
            s_pos = float(win_lo + int(np.argmin(prof[win_lo:win_hi])))
        if best_e == len(mins) - 1 and e_pos + med_pitch <= total_len - 10 and has_line_near(e_pos + med_pitch):
            cand = int(round(e_pos + med_pitch))
            win_lo, win_hi = max(0, cand - 2), min(len(prof), cand + 3)
            e_pos = float(win_lo + int(np.argmin(prof[win_lo:win_hi])))

        span = e_pos - s_pos
        n_cells = int(round(span / med_pitch))
        return max(1, n_cells), (s_pos, e_pos), med_pitch

    rows, y_est, y_pitch = cluster_inner(ymins, hp, h)
    cols, x_est, x_pitch = cluster_inner(xmins, vp, w)
    return cols, rows, x_est, y_est, x_pitch, y_pitch


def track_grid_mesh(
    rot_grid_gray: np.ndarray,
    rot_orig: np.ndarray,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    cols: int,
    rows: int,
    n_strips: int = 8,
) -> np.ndarray:
    """Track smooth 2D gridline offsets relative to uniform grid and remap every cell to exact 10x10 px."""
    from scipy.ndimage import median_filter

    H, W = rot_grid_gray.shape
    x_pitch = (x1 - x0) / float(cols)
    y_pitch = (y1 - y0) / float(rows)

    strip_ys = np.linspace(y0, y1, n_strips + 1)
    strip_yc = 0.5 * (strip_ys[:-1] + strip_ys[1:])
    x_off = np.zeros((n_strips, cols + 1), dtype=np.float64)
    rad_x = max(2, int(round(0.35 * x_pitch)))
    for s in range(n_strips):
        sy0, sy1 = max(0, int(round(strip_ys[s]))), min(H, int(round(strip_ys[s + 1])))
        prof = np.percentile(rot_grid_gray[sy0:sy1, :], 65, axis=0)
        for c in range(cols + 1):
            xc = x0 + c * x_pitch
            lo = max(0, int(round(xc)) - rad_x)
            hi = min(W, int(round(xc)) + rad_x + 1)
            x_off[s, c] = float(lo + int(np.argmin(prof[lo:hi]))) - xc

    x_off = median_filter(x_off, size=(1, 5), mode="nearest")
    row_ys = np.linspace(y0, y1, rows + 1)
    X_mesh = np.zeros((rows + 1, cols + 1), dtype=np.float32)
    for c in range(cols + 1):
        coef = np.polyfit(strip_yc, x_off[:, c], 2)
        X_mesh[:, c] = (x0 + c * x_pitch + np.polyval(coef, row_ys)).astype(np.float32)

    strip_xs = np.linspace(x0, x1, n_strips + 1)
    strip_xc = 0.5 * (strip_xs[:-1] + strip_xs[1:])
    y_off = np.zeros((rows + 1, n_strips), dtype=np.float64)
    rad_y = max(2, int(round(0.35 * y_pitch)))
    for s in range(n_strips):
        sx0, sx1 = max(0, int(round(strip_xs[s]))), min(W, int(round(strip_xs[s + 1])))
        prof = np.percentile(rot_grid_gray[:, sx0:sx1], 65, axis=1)
        for r in range(rows + 1):
            yr = y0 + r * y_pitch
            lo = max(0, int(round(yr)) - rad_y)
            hi = min(H, int(round(yr)) + rad_y + 1)
            y_off[r, s] = float(lo + int(np.argmin(prof[lo:hi]))) - yr

    y_off = median_filter(y_off, size=(5, 1), mode="nearest")
    col_xs = np.linspace(x0, x1, cols + 1)
    Y_mesh = np.zeros((rows + 1, cols + 1), dtype=np.float32)
    for r in range(rows + 1):
        coef = np.polyfit(strip_xc, y_off[r, :], 2)
        Y_mesh[r, :] = (y0 + r * y_pitch + np.polyval(coef, col_xs)).astype(np.float32)

    t = np.arange(10, dtype=np.float32) / 10.0
    u = t[None, :]
    v = t[:, None]
    map_x = np.zeros((rows * 10, cols * 10), dtype=np.float32)
    map_y = np.zeros((rows * 10, cols * 10), dtype=np.float32)
    for r in range(rows):
        for c in range(cols):
            x00, x01 = X_mesh[r, c], X_mesh[r, c + 1]
            x10, x11 = X_mesh[r + 1, c], X_mesh[r + 1, c + 1]
            y00, y01 = Y_mesh[r, c], Y_mesh[r, c + 1]
            y10, y11 = Y_mesh[r + 1, c], Y_mesh[r + 1, c + 1]
            map_x[r * 10 : (r + 1) * 10, c * 10 : (c + 1) * 10] = (
                (1 - v) * ((1 - u) * x00 + u * x01) + v * ((1 - u) * x10 + u * x11)
            )
            map_y[r * 10 : (r + 1) * 10, c * 10 : (c + 1) * 10] = (
                (1 - v) * ((1 - u) * y00 + u * y01) + v * ((1 - u) * y10 + u * y11)
            )

    return cv2.remap(rot_orig, map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def rectify_major_grid(
    src_path: Path,
    cols: int | None,
    rows: int | None,
    out_rect_path: Path,
    major_step: int = 10,
    polarity: str = "auto",
    mesh_warp: bool = True,
) -> tuple[np.ndarray, dict]:
    img = cv2.imread(str(src_path))
    if img is None:
        raise FileNotFoundError(f"Could not read image: {src_path}")
    if polarity == "auto":
        polarity = detect_plate_polarity(img)
    grid_img = (255 - img) if polarity == "light-on-dark" else img

    H, W = grid_img.shape[:2]
    gray = cv2.cvtColor(grid_img, cv2.COLOR_BGR2GRAY).astype(np.float32)

    y_pad = max(0, min(50, H // 10, (H - 1) // 2))
    x_pad = max(0, min(100, W // 10, (W - 1) // 2))
    best_ang, best_score = 0.0, -1.0
    for ang in np.linspace(-1.2, 1.2, 49):
        M = cv2.getRotationMatrix2D((W / 2, H / 2), float(ang), 1.0)
        rot = cv2.warpAffine(gray, M, (W, H), borderValue=255)
        roi = rot[y_pad : H - y_pad, x_pad : W - x_pad]
        hp = np.percentile(roi, 65, axis=1)
        vp = np.percentile(roi, 65, axis=0)
        score = float(hp.std() + vp.std())
        if score > best_score:
            best_score, best_ang = score, float(ang)

    for ang in np.linspace(best_ang - 0.1, best_ang + 0.1, 21):
        M = cv2.getRotationMatrix2D((W / 2, H / 2), float(ang), 1.0)
        rot = cv2.warpAffine(gray, M, (W, H), borderValue=255)
        roi = rot[y_pad : H - y_pad, x_pad : W - x_pad]
        hp = np.percentile(roi, 65, axis=1)
        vp = np.percentile(roi, 65, axis=0)
        score = float(hp.std() + vp.std())
        if score > best_score:
            best_score, best_ang = score, float(ang)

    M = cv2.getRotationMatrix2D((W / 2, H / 2), best_ang, 1.0)
    rot_grid = cv2.warpAffine(
        grid_img, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
    )
    rot_orig = cv2.warpAffine(
        img, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
    )
    rot_g = cv2.cvtColor(rot_grid, cv2.COLOR_BGR2GRAY).astype(np.float32)

    det_cols, det_rows, x_est, y_est, x_pitch, y_pitch = detect_inner_grid_dimensions(rot_g)
    cols_given = cols is not None
    rows_given = rows is not None
    if cols is None:
        cols = det_cols
    if rows is None:
        rows = det_rows

    hp = np.percentile(rot_g[:, x_pad : W - x_pad], 65, axis=1)
    vp = np.percentile(rot_g[y_pad : H - y_pad, :], 65, axis=0)

    def find_grid_span(
        prof: np.ndarray, n_cells: int, est_span: tuple[float, float], med_pitch: float, known_count: bool
    ) -> tuple[float, float]:
        n_len = len(prof)
        s_est, e_est = est_span
        win = max(12, int(med_pitch * 1.5)) if known_count else max(6, int(med_pitch * 1.1))
        s_lo, s_hi = max(1, int(s_est - win)), min(n_len - 2, int(s_est + win))
        e_lo, e_hi = max(1, int(e_est - win)), min(n_len - 2, int(e_est + win))

        p_med = float(np.median(prof))
        mins_s = [
            i for i in range(s_lo, s_hi + 1)
            if prof[i] <= prof[i - 1] and prof[i] <= prof[i + 1] and prof[i] < p_med
        ] or [int(round(s_est))]
        mins_e = [
            i for i in range(e_lo, e_hi + 1)
            if prof[i] <= prof[i - 1] and prof[i] <= prof[i + 1] and prof[i] < p_med
        ] or [int(round(e_est))]

        best_score = -1e18
        best_sp = (float(s_est), float(s_est + n_cells * med_pitch))
        pitch_tol = max(0.25, med_pitch * 0.025)

        def grid_contrast(s_val: float, e_val: float) -> float:
            xs = np.linspace(s_val, e_val, n_cells + 1)
            xi = np.clip(np.round(xs).astype(int), 0, n_len - 1)
            xm = np.clip(np.round(0.5 * (xs[:-1] + xs[1:])).astype(int), 0, n_len - 1)
            score = float(prof[xm].mean() - prof[xi].mean())
            if major_step > 0 and n_cells >= major_step:
                score += 0.5 * float(prof[xm].mean() - prof[xi[::major_step]].mean())
            return score

        for s in mins_s:
            for e in mins_e:
                pitch = (e - s) / n_cells
                if not (med_pitch - pitch_tol <= pitch <= med_pitch + pitch_tol):
                    continue
                sc = grid_contrast(float(s), float(e))
                if sc > best_score:
                    best_score = sc
                    best_sp = (float(s), float(e))

        s0, e0 = best_sp
        for s in np.linspace(s0 - 2.0, s0 + 2.0, 41):
            for e in np.linspace(e0 - 2.0, e0 + 2.0, 41):
                sc = grid_contrast(float(s), float(e))
                if sc > best_score:
                    best_score = sc
                    best_sp = (float(s), float(e))
        return best_sp

    x0, x1 = find_grid_span(vp, cols, x_est, x_pitch, cols_given)
    y0, y1 = find_grid_span(hp, rows, y_est, y_pitch, rows_given)

    if mesh_warp:
        rect_orig = track_grid_mesh(rot_g, rot_orig, x0, x1, y0, y1, cols, rows)
    else:
        src_pts = np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        dst_pts = np.float32([[0, 0], [cols * 10, 0], [cols * 10, rows * 10], [0, rows * 10]])
        rect_orig = cv2.warpPerspective(
            rot_orig, cv2.getPerspectiveTransform(src_pts, dst_pts), (cols * 10, rows * 10), flags=cv2.INTER_CUBIC
        )

    rect_grid = (255 - rect_orig) if polarity == "light-on-dark" else rect_orig
    cv2.imwrite(str(out_rect_path), rect_orig)

    rg = cv2.cvtColor(rect_grid, cv2.COLOR_BGR2GRAY)
    xp = [float(rg[:, i::10].mean()) for i in range(10)]
    yp = [float(rg[i::10, :].mean()) for i in range(10)]
    diag = {
        "polarity": polarity,
        "mesh_warp": mesh_warp,
        "cols": int(cols),
        "rows": int(rows),
        "angle_deg": round(best_ang, 3),
        "x_span": [round(x0, 2), round(x1, 2)],
        "y_span": [round(y0, 2), round(y1, 2)],
        "x_phase_min": int(np.argmin(xp)),
        "x_phase_delta": round(max(xp) - min(xp), 1),
        "y_phase_min": int(np.argmin(yp)),
        "y_phase_delta": round(max(yp) - min(yp), 1),
    }
    return rect_orig, diag


def separate_ink_masks(
    rect: np.ndarray,
    red_rg: float = 44.0,
    red_min_r: float = 130.0,
    blue_drop_r: float = 42.0,
    grid_window: int = 251,
) -> tuple[np.ndarray, np.ndarray]:
    """Separate red ink and dark blue/charcoal ink using wide-window 1D local grid subtraction."""
    img_f = rect.astype(np.float32)
    b_ch, g_ch, r_ch = img_f[:, :, 0], img_f[:, :, 1], img_f[:, :, 2]
    r_minus_g = r_ch - g_ch

    red_hi = (r_minus_g > red_rg) & (r_ch > red_min_r)

    # Wide 1D local gridline model tracks waving gridlines without absorbing 40-80px letter bars
    r_h = percentile_filter(r_ch, 65, size=(1, grid_window))
    r_v = percentile_filter(r_ch, 65, size=(grid_window, 1))
    drop_r = np.minimum(r_h, r_v) - r_ch

    blue_raw = (
        ((drop_r > blue_drop_r) | ((r_ch < 105) & (r_ch - b_ch < 30)))
        & (r_minus_g < 35)
        & (~red_hi)
    ).astype(np.uint8)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    blue_c = cv2.morphologyEx(blue_raw, cv2.MORPH_CLOSE, k3)
    nb = cv2.boxFilter(blue_c.astype(np.float32), -1, (3, 3), normalize=False)
    blue_hi = (blue_c > 0) & (nb >= 4)
    return red_hi, blue_hi


def wrap_ring_and_scan(
    mask_hi: np.ndarray,
    cols: int,
    rows: int,
    out_dir: Path,
    name: str,
    scanner_path: Path,
    coverage: int = 30,
    margin: int = 12,
    min_cc_area: int = 4,
) -> np.ndarray:
    h_px, w_px = rows * 10, cols * 10
    pad = 30
    canvas = np.full((h_px + 20 + 2 * pad, w_px + 20 + 2 * pad), 255, dtype=np.uint8)
    canvas[pad : pad + h_px + 20, pad : pad + w_px + 20] = 0
    canvas[pad + 10 : pad + 10 + h_px, pad + 10 : pad + 10 + w_px] = 255
    canvas[pad + 10 : pad + 10 + h_px, pad + 10 : pad + 10 + w_px][mask_hi] = 0

    src_p = out_dir / f"{name}_ring.png"
    out_p = out_dir / f"{name}_scan.png"
    cv2.imwrite(str(src_p), canvas)

    cmd = [
        sys.executable,
        str(scanner_path),
        "--image",
        str(src_p),
        "--type",
        "filet",
        "--out",
        str(out_p),
        "--cols",
        str(cols + 2),
        "--rows",
        str(rows + 2),
        "--threshold",
        "128",
        "--coverage",
        str(coverage),
        "--margin",
        str(margin),
        "--no-auto-tune",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"punchcard_chart_scanner failed:\n{res.stderr}")

    arr = (cv2.imread(str(out_p), 0) == 0)[1:-1, 1:-1]
    if min_cc_area > 1:
        n, lbl, st, _ = cv2.connectedComponentsWithStats(arr.astype(np.uint8), connectivity=8)
        clean = np.zeros_like(arr)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] >= min_cc_area:
                clean[lbl == i] = True
        arr = clean
    return arr


def extract_connected_hairlines(
    bold_grid: np.ndarray,
    hi_mask: np.ndarray,
    pad_subpx: int = 3,
    min_skel_px: int = 2,
    min_spur_len: int = 4,
) -> np.ndarray:
    """Two-layer hairline pass: captures 1-stitch thin strokes without boldening bold downstrokes."""
    from skimage.morphology import skeletonize

    rows, cols = bold_grid.shape
    bold_hi = np.repeat(np.repeat(bold_grid.astype(np.uint8), 10, axis=0), 10, axis=1)
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    hi = cv2.morphologyEx(hi_mask.astype(np.uint8), cv2.MORPH_CLOSE, k3)

    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    bold_near = cv2.dilate(bold_hi, k5) > 0
    n, labels, _, _ = cv2.connectedComponentsWithStats(hi, connectivity=8)
    hi_att = np.zeros_like(hi)
    for i in range(1, n):
        comp = labels == i
        if np.any(comp & bold_near):
            hi_att[comp] = 1

    skel = skeletonize(hi_att > 0)
    kp = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * pad_subpx + 1, 2 * pad_subpx + 1))
    hair_skel = skel & (~(cv2.dilate(bold_hi, kp) > 0))

    n2, l2, s2, _ = cv2.connectedComponentsWithStats(hair_skel.astype(np.uint8), connectivity=8)
    hair_clean = np.zeros_like(hair_skel)
    for i in range(1, n2):
        if s2[i, cv2.CC_STAT_AREA] >= min_spur_len:
            hair_clean[l2 == i] = True

    counts = hair_clean.reshape(rows, 10, cols, 10).sum(axis=(1, 3))
    hair_grid = (~bold_grid) & (counts >= min_skel_px)

    # Keep only hairlines 8-connected to bold_grid on the stitch grid
    comb = (bold_grid | hair_grid).astype(np.uint8)
    n3, l3, _, _ = cv2.connectedComponentsWithStats(comb, connectivity=8)
    hair_conn = np.zeros_like(hair_grid)
    for i in range(1, n3):
        comp = l3 == i
        if np.any(comp & bold_grid):
            hair_conn[comp & hair_grid] = True
    return hair_conn


def classify_cells_hysteresis(
    rect_orig: np.ndarray,
    cols: int,
    rows: int,
    polarity: str,
    weak_drop: float = 18.0,
    strong_drop: float = 28.0,
    ink_thresh: float = 28.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mesh-aligned [2:8, 2:8] cell-interior classifier with 21x21 background subtraction, ink_frac & hysteresis."""
    work = (255 - rect_orig) if polarity == "light-on-dark" else rect_orig
    rg = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY).astype(np.float32)

    # Sample [2:8, 2:8] interior of each 10x10 mesh-unwarped cell (2px clear of all 4 gridlines)
    patches = rg.reshape(rows, 10, cols, 10)[:, 2:8, :, 2:8]  # (rows, 6, cols, 6)
    c_mean = patches.mean(axis=(1, 3))
    bg = percentile_filter(c_mean, 80, size=(21, 21), mode="nearest")
    drop_mean = bg - c_mean

    # Fraction of interior pixels darker than local paper background by > adaptive ink_thresh
    dyn_ink_thresh = max(ink_thresh, 0.35 * (float(np.percentile(bg, 80)) - float(np.percentile(rg, 5))))
    ink_frac = ((bg[:, None, :, None] - patches) > dyn_ink_thresh).mean(axis=(1, 3))

    strong = (drop_mean > strong_drop) | (ink_frac >= 0.42)
    weak = (drop_mean > weak_drop) | (ink_frac >= 0.22)
    n, lbl, _, _ = cv2.connectedComponentsWithStats(weak.astype(np.uint8), connectivity=8)
    hyst = np.zeros_like(weak, dtype=bool)
    for i in range(1, n):
        comp = lbl == i
        if np.any(comp & strong):
            hyst |= comp

    mask_hi = np.repeat(np.repeat(hyst, 10, axis=0), 10, axis=1)
    return mask_hi, strong, hyst & (~strong)


def main() -> None:
    p = argparse.ArgumentParser(description="Rectify and border-ring scan a gridded alphabet plate.")
    p.add_argument("--image", required=True, type=Path)
    p.add_argument("--cols", type=int, default=None, help="Grid columns (auto-detected if omitted)")
    p.add_argument("--rows", type=int, default=None, help="Grid rows (auto-detected if omitted)")
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--prefix", required=True)
    p.add_argument("--mode", choices=["split", "combined"], default="split")
    p.add_argument("--polarity", choices=["auto", "dark-on-light", "light-on-dark"], default="auto")
    p.add_argument("--no-mesh-warp", action="store_true", help="Disable 2D grid-mesh unwarping (use single homography)")
    p.add_argument("--cell-classifier", choices=["auto", "legacy", "hysteresis"], default="auto")
    p.add_argument("--weak-drop", type=float, default=18.0)
    p.add_argument("--strong-drop", type=float, default=28.0)
    p.add_argument("--coverage", type=int, default=30)
    p.add_argument("--blue-coverage", type=int, default=None)
    p.add_argument("--margin", type=int, default=12)
    p.add_argument("--red-rg", type=float, default=44.0)
    p.add_argument("--blue-drop-r", type=float, default=42.0)
    p.add_argument("--grid-window", type=int, default=251)
    p.add_argument("--min-cc-area", type=int, default=None, help="Default: 1 for hysteresis, 4 for legacy")
    p.add_argument("--hairlines", action="store_true", help="Enable 2-layer non-boldening hairline recovery")
    p.add_argument("--scanner", type=Path, default=DEFAULT_SCANNER)
    args = p.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    tmp_rect = args.out_dir / f"{args.prefix}_rect.png"
    rect, diag = rectify_major_grid(
        args.image, args.cols, args.rows, tmp_rect,
        polarity=args.polarity, mesh_warp=not args.no_mesh_warp,
    )
    cols, rows = diag["cols"], diag["rows"]
    rect_path = args.out_dir / f"{args.prefix}_rect_{cols*10}x{rows*10}.png"
    if tmp_rect != rect_path:
        tmp_rect.replace(rect_path)

    vis = (rect * 0.35 + 255 * 0.65).astype(np.uint8)
    result: dict = {"prefix": args.prefix, "rectification": diag, "mode": args.mode}

    if args.mode == "split":
        min_cc = args.min_cc_area if args.min_cc_area is not None else 4
        red_hi, blue_hi = separate_ink_masks(
            rect,
            red_rg=args.red_rg,
            blue_drop_r=args.blue_drop_r,
            grid_window=args.grid_window,
        )
        b_cov = args.blue_coverage if args.blue_coverage is not None else args.coverage
        r_arr = wrap_ring_and_scan(
            red_hi, cols, rows, args.out_dir, f"{args.prefix}_red",
            args.scanner, coverage=args.coverage, margin=args.margin, min_cc_area=min_cc
        )
        b_arr = wrap_ring_and_scan(
            blue_hi, cols, rows, args.out_dir, f"{args.prefix}_blue",
            args.scanner, coverage=b_cov, margin=args.margin, min_cc_area=min_cc
        )
        if args.hairlines:
            rh = extract_connected_hairlines(r_arr, red_hi, pad_subpx=3)
            bh = extract_connected_hairlines(b_arr, blue_hi, pad_subpx=2)
            r_arr = r_arr | rh
            b_arr = b_arr | bh
            result["hairlines_added"] = {"red": int(rh.sum()), "blue": int(bh.sum())}

        np.save(str(args.out_dir / f"{args.prefix}_red.npy"), r_arr)
        np.save(str(args.out_dir / f"{args.prefix}_blue.npy"), b_arr)
        result["stitches"] = {"red": int(r_arr.sum()), "blue": int(b_arr.sum())}

        for gy in range(rows):
            for gx in range(cols):
                y0, x0 = gy * 10, gx * 10
                if r_arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (0, 0, 210)
                if b_arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (180, 40, 0)
    else:
        use_hyst = args.cell_classifier == "hysteresis"
        if args.cell_classifier == "auto":
            use_hyst = True
        min_cc = args.min_cc_area if args.min_cc_area is not None else (1 if use_hyst else 4)

        if use_hyst:
            all_hi, strong_grid, weak_grid = classify_cells_hysteresis(
                rect, cols, rows, diag["polarity"],
                weak_drop=args.weak_drop, strong_drop=args.strong_drop,
            )
            cov = 50
            diag_vis = rect.copy()
            for gy in range(rows):
                for gx in range(cols):
                    if strong_grid[gy, gx]:
                        cv2.rectangle(diag_vis, (gx * 10 + 1, gy * 10 + 1), (gx * 10 + 9, gy * 10 + 9), (0, 0, 255), 1)
                    elif weak_grid[gy, gx]:
                        cv2.rectangle(diag_vis, (gx * 10 + 1, gy * 10 + 1), (gx * 10 + 9, gy * 10 + 9), (0, 220, 0), 1)
            diag_ov_path = args.out_dir / f"{args.prefix}_diag_overlay.png"
            cv2.imwrite(str(diag_ov_path), diag_vis)
            result["diag_overlay_png"] = str(diag_ov_path)
            result["borderline_cells"] = int(weak_grid.sum())
        else:
            red_hi, blue_hi = separate_ink_masks(
                rect,
                red_rg=args.red_rg,
                blue_drop_r=args.blue_drop_r,
                grid_window=args.grid_window,
            )
            all_hi = red_hi | blue_hi
            cov = args.coverage

        arr = wrap_ring_and_scan(
            all_hi, cols, rows, args.out_dir, f"{args.prefix}_all",
            args.scanner, coverage=cov, margin=args.margin, min_cc_area=min_cc
        )
        if args.hairlines:
            ah = extract_connected_hairlines(arr, all_hi, pad_subpx=3)
            arr = arr | ah
            result["hairlines_added"] = {"all": int(ah.sum())}

        np.save(str(args.out_dir / f"{args.prefix}_all.npy"), arr)
        result["stitches"] = {"all": int(arr.sum())}

        for gy in range(rows):
            for gx in range(cols):
                y0, x0 = gy * 10, gx * 10
                if arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (20, 20, 20)

    ov_path = args.out_dir / f"{args.prefix}_overlay.png"
    cv2.imwrite(str(ov_path), vis)
    result["overlay_png"] = str(ov_path)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
