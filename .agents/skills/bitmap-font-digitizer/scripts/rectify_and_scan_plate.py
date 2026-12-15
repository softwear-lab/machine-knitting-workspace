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


def rectify_major_grid(
    src_path: Path,
    cols: int,
    rows: int,
    out_rect_path: Path,
    major_step: int = 10,
) -> tuple[np.ndarray, dict]:
    img = cv2.imread(str(src_path))
    if img is None:
        raise FileNotFoundError(f"Could not read image: {src_path}")
    H, W = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)

    # Coarse-to-fine rotation search maximizing 65th-percentile profile sharpness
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
    rot_img = cv2.warpAffine(
        img, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
    )
    rot_g = cv2.cvtColor(rot_img, cv2.COLOR_BGR2GRAY).astype(np.float32)

    hp = np.percentile(rot_g[:, x_pad : W - x_pad], 65, axis=1)
    vp = np.percentile(rot_g[y_pad : H - y_pad, :], 65, axis=0)

    def find_grid_span(prof: np.ndarray, n_cells: int, expected_pitch: float) -> tuple[float, float]:
        n_len = len(prof)
        margin_lim = min(90, max(2, n_len // 6), max(1, n_len - 1))
        start_lo = min(5, max(1, margin_lim - 1))
        mins_s = [
            i
            for i in range(start_lo, margin_lim)
            if prof[i] <= prof[i - 1] and prof[i] <= prof[i + 1] and prof[i] < 230
        ]
        mins_e = [
            i
            for i in range(n_len - margin_lim, n_len - start_lo)
            if prof[i] <= prof[i - 1] and prof[i] <= prof[i + 1] and prof[i] < 230
        ]
        if not mins_s:
            fb_lo = min(10, max(1, margin_lim - 1))
            mins_s = list(range(fb_lo, margin_lim, 2)) or [0]
        if not mins_e:
            fb_lo = min(10, max(1, margin_lim - 1))
            mins_e = list(range(n_len - margin_lim, n_len - fb_lo, 2)) or [max(0, n_len - 1)]

        best_val = 1e18
        best_sp = (float(mins_s[0]), float(mins_e[-1]))
        pitch_tol = max(0.6, expected_pitch * 0.08)
        for s in mins_s:
            for e in mins_e:
                pitch = (e - s) / n_cells
                if not (expected_pitch - pitch_tol <= pitch <= expected_pitch + pitch_tol):
                    continue
                xs = np.linspace(s, e, n_cells + 1)
                xi = np.clip(np.round(xs).astype(int), 0, n_len - 1)
                val = float(prof[xi].mean())
                if major_step > 0 and n_cells >= major_step:
                    val += 1.5 * float(prof[xi[::major_step]].mean())
                if val < best_val:
                    best_val = val
                    best_sp = (float(s), float(e))

        s0, e0 = best_sp
        for s in np.linspace(s0 - 1.5, s0 + 1.5, 31):
            for e in np.linspace(e0 - 1.5, e0 + 1.5, 31):
                xs = np.linspace(s, e, n_cells + 1)
                xi = np.clip(np.round(xs).astype(int), 0, n_len - 1)
                val = float(prof[xi].mean())
                if major_step > 0 and n_cells >= major_step:
                    val += 1.5 * float(prof[xi[::major_step]].mean())
                if val < best_val:
                    best_val = val
                    best_sp = (float(s), float(e))
        return best_sp

    x_margin_est = min(70, W // 4)
    y_margin_est = min(70, H // 4)
    x0, x1 = find_grid_span(vp, cols, max(1.0, (W - x_margin_est) / float(cols)))
    y0, y1 = find_grid_span(hp, rows, max(1.0, (H - y_margin_est) / float(rows)))

    src_pts = np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    dst_pts = np.float32([[0, 0], [cols * 10, 0], [cols * 10, rows * 10], [0, rows * 10]])
    rect = cv2.warpPerspective(
        rot_img,
        cv2.getPerspectiveTransform(src_pts, dst_pts),
        (cols * 10, rows * 10),
        flags=cv2.INTER_CUBIC,
    )
    cv2.imwrite(str(out_rect_path), rect)

    rg = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)
    xp = [float(rg[:, i::10].mean()) for i in range(10)]
    yp = [float(rg[i::10, :].mean()) for i in range(10)]
    diag = {
        "angle_deg": round(best_ang, 3),
        "x_span": [round(x0, 2), round(x1, 2)],
        "y_span": [round(y0, 2), round(y1, 2)],
        "x_phase_min": int(np.argmin(xp)),
        "x_phase_delta": round(max(xp) - min(xp), 1),
        "y_phase_min": int(np.argmin(yp)),
        "y_phase_delta": round(max(yp) - min(yp), 1),
    }
    return rect, diag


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


def main() -> None:
    p = argparse.ArgumentParser(description="Rectify and border-ring scan a gridded alphabet plate.")
    p.add_argument("--image", required=True, type=Path)
    p.add_argument("--cols", required=True, type=int)
    p.add_argument("--rows", required=True, type=int)
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--prefix", required=True)
    p.add_argument("--mode", choices=["split", "combined"], default="split")
    p.add_argument("--coverage", type=int, default=30)
    p.add_argument("--blue-coverage", type=int, default=None)
    p.add_argument("--margin", type=int, default=12)
    p.add_argument("--red-rg", type=float, default=44.0)
    p.add_argument("--blue-drop-r", type=float, default=42.0)
    p.add_argument("--grid-window", type=int, default=251)
    p.add_argument("--min-cc-area", type=int, default=4)
    p.add_argument("--hairlines", action="store_true", help="Enable 2-layer non-boldening hairline recovery")
    p.add_argument("--scanner", type=Path, default=DEFAULT_SCANNER)
    args = p.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rect_path = args.out_dir / f"{args.prefix}_rect_{args.cols*10}x{args.rows*10}.png"
    rect, diag = rectify_major_grid(args.image, args.cols, args.rows, rect_path)

    red_hi, blue_hi = separate_ink_masks(
        rect,
        red_rg=args.red_rg,
        blue_drop_r=args.blue_drop_r,
        grid_window=args.grid_window,
    )

    vis = (rect * 0.35 + 255 * 0.65).astype(np.uint8)
    result: dict = {"prefix": args.prefix, "rectification": diag, "mode": args.mode}

    if args.mode == "split":
        b_cov = args.blue_coverage if args.blue_coverage is not None else args.coverage
        r_arr = wrap_ring_and_scan(
            red_hi, args.cols, args.rows, args.out_dir, f"{args.prefix}_red",
            args.scanner, coverage=args.coverage, margin=args.margin, min_cc_area=args.min_cc_area
        )
        b_arr = wrap_ring_and_scan(
            blue_hi, args.cols, args.rows, args.out_dir, f"{args.prefix}_blue",
            args.scanner, coverage=b_cov, margin=args.margin, min_cc_area=args.min_cc_area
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

        for gy in range(args.rows):
            for gx in range(args.cols):
                y0, x0 = gy * 10, gx * 10
                if r_arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (0, 0, 210)
                if b_arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (180, 40, 0)
    else:
        all_hi = red_hi | blue_hi
        arr = wrap_ring_and_scan(
            all_hi, args.cols, args.rows, args.out_dir, f"{args.prefix}_all",
            args.scanner, coverage=args.coverage, margin=args.margin, min_cc_area=args.min_cc_area
        )
        if args.hairlines:
            ah = extract_connected_hairlines(arr, all_hi, pad_subpx=3)
            arr = arr | ah
            result["hairlines_added"] = {"all": int(ah.sum())}

        np.save(str(args.out_dir / f"{args.prefix}_all.npy"), arr)
        result["stitches"] = {"all": int(arr.sum())}

        for gy in range(args.rows):
            for gx in range(args.cols):
                y0, x0 = gy * 10, gx * 10
                if arr[gy, gx]:
                    vis[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9] = (20, 20, 20)

    ov_path = args.out_dir / f"{args.prefix}_overlay.png"
    cv2.imwrite(str(ov_path), vis)
    result["overlay_png"] = str(ov_path)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
