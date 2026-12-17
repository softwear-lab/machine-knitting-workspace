#!/usr/bin/env python3
"""Automated benchmark evaluator for rectify_and_scan_plate.py against verified ground-truth fonts.

Measures per-glyph IoU, exact-glyph match rate (IoU == 1.0), missed/extra pixels,
background false positives, and auto-detect (cols, rows, polarity) accuracy.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
RECTIFY_SCRIPT = SCRIPT_DIR / "rectify_and_scan_plate.py"
FONTS_DIR = Path("/home/antigravity/softwear-lab/machine-knitting-workspace/tools/fonts")
DEFAULT_CACHE = Path("/tmp/digitizer_eval_cache")

BENCHMARKS = [
    {
        "id": "italian-cutwork-lower-4",
        "drive_id": "1kIzEX_Ezf0I1cEfSRTlJMo1jLyQdoERh",
        "cache_name": "italian_cutwork.png",
        "cols": 60,
        "rows": 46,
        "mode": "combined",
        "polarity": "light-on-dark",
        "sheet": FONTS_DIR / "italian-cutwork-lower-4/sheet.pbm",
        "boxes": FONTS_DIR / "italian-cutwork-lower-4/glyph_boxes.json",
    },
    {
        "id": "priscilla-blackletter-lower-9",
        "drive_id": "1gTm0he-FN274SqvsB-lA7zAinJNwVQZw",
        "cache_name": "priscilla_blackletter.png",
        "cols": 95,
        "rows": 51,
        "mode": "combined",
        "polarity": "dark-on-light",
        "sheet": FONTS_DIR / "priscilla-blackletter-lower-9/sheet.pbm",
        "boxes": FONTS_DIR / "priscilla-blackletter-lower-9/glyph_boxes.json",
    },
    {
        "id": "dmc-couture-caps-7",
        "drive_id": "14BsyRQ3oLdk-3A7bwWQqjrYb0NcRNDZM",
        "cache_name": "dmc_couture.png",
        "cols": 75,
        "rows": 43,
        "mode": "combined",
        "polarity": "dark-on-light",
        "sheet": FONTS_DIR / "dmc-couture-caps-7/sheet.pbm",
        "boxes": FONTS_DIR / "dmc-couture-caps-7/glyph_boxes.json",
    },
    {
        "id": "mab-script-9",
        "drive_id": "1aIj1H3TZr38TXHEnRGc-Dlfs7BzwGQT0",
        "cache_name": "mab_script.png",
        "cols": 110,
        "rows": 80,
        "mode": "combined",
        "polarity": "dark-on-light",
        "sheet": Path(
            "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/feb0ebf0-faf8-48b4-83ef-ddfaa4bd0e39/scratch/font_intake/plate_3/clean80/sheet_hyst.png"
        ),
        "boxes": Path(
            "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/feb0ebf0-faf8-48b4-83ef-ddfaa4bd0e39/scratch/font_intake/plate_3/clean80/glyph_boxes_hyst.json"
        ),
    },
]


def load_verbatim_glyphs(sheet_path: Path, boxes_path: Path) -> list[tuple[str, np.ndarray]]:
    sheet = np.array(Image.open(sheet_path).convert("1")) == 0
    boxes = json.loads(boxes_path.read_text())
    meta = boxes.get("_meta", {})
    constructed = set(meta.get("constructed_glyphs", []))

    seen_boxes: set[tuple[int, int, int, int]] = set()
    glyphs: list[tuple[str, np.ndarray]] = []
    for ch, b in boxes.items():
        if ch.startswith("_") or ch in constructed:
            continue
        box_key = (int(b["x0"]), int(b["y0"]), int(b["x1"]), int(b["y1"]))
        if box_key in seen_boxes:
            continue
        seen_boxes.add(box_key)
        crop = sheet[b["y0"] : b["y1"] + 1, b["x0"] : b["x1"] + 1].copy()
        if crop.sum() > 0:
            glyphs.append((ch, crop))
    return glyphs


def best_match_glyph(
    glyph: np.ndarray, arr: np.ndarray, used: np.ndarray
) -> tuple[float, int, int, tuple[int, int]]:
    """Find best IoU placement of glyph in arr avoiding already-used pixels where possible."""
    gh, gw = glyph.shape
    H, W = arr.shape
    if gh > H or gw > W:
        return 0.0, int(glyph.sum()), 0, (0, 0)

    g_sum = int(glyph.sum())
    best_iou = -1.0
    best_missed = g_sum
    best_extra = 0
    best_pos = (0, 0)

    # Pre-filter candidate rows/cols by checking 1-px overlap
    for r in range(H - gh + 1):
        sub_row = arr[r : r + gh, :]
        if not sub_row.any():
            continue
        for c in range(W - gw + 1):
            patch = sub_row[:, c : c + gw]
            inter = int((glyph & patch).sum())
            if inter == 0:
                continue
            # Penalize overlapping an already-matched glyph's pixels
            overlap_used = int((glyph & used[r : r + gh, c : c + gw]).sum())
            if overlap_used > g_sum // 2:
                continue
            union = int((glyph | patch).sum())
            iou = inter / float(union) if union > 0 else 0.0
            if iou > best_iou:
                best_iou = iou
                best_missed = g_sum - inter
                best_extra = int((patch & (~glyph)).sum())
                best_pos = (r, c)

    if best_iou < 0:
        return 0.0, g_sum, 0, (0, 0)
    return best_iou, best_missed, best_extra, best_pos


def run_scan(
    img_path: Path, out_dir: Path, prefix: str, mode: str, cols: int | None, rows: int | None
) -> tuple[dict, np.ndarray]:
    cmd = [
        sys.executable,
        str(RECTIFY_SCRIPT),
        "--image",
        str(img_path),
        "--mode",
        mode,
        "--out-dir",
        str(out_dir),
        "--prefix",
        prefix,
    ]
    if cols is not None and rows is not None:
        cmd.extend(["--cols", str(cols), "--rows", str(rows)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Scan failed for {prefix}:\n{res.stderr}")
    info = json.loads(res.stdout)
    arr = np.load(out_dir / f"{prefix}_all.npy")
    return info, arr


def evaluate_plate(bm: dict, cache_dir: Path, out_root: Path, run_auto: bool = True) -> dict:
    img_path = cache_dir / bm["cache_name"]
    if not img_path.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["gdrive", "readonly", "download", bm["drive_id"], "--out", str(img_path)],
            check=True,
        )

    glyphs = load_verbatim_glyphs(bm["sheet"], bm["boxes"])
    # Match largest glyphs first so small glyphs (like i/c) don't steal sub-regions
    glyphs_sorted = sorted(glyphs, key=lambda t: int(t[1].sum()), reverse=True)

    # Mode A: Known (cols, rows)
    out_known = out_root / bm["id"] / "known"
    info_k, arr_k = run_scan(img_path, out_known, "known", bm["mode"], bm["cols"], bm["rows"])

    used = np.zeros_like(arr_k, dtype=bool)
    exact_cnt = 0
    ious = []
    tot_missed = 0
    tot_extra = 0
    imperfect = []
    for ch, g in glyphs_sorted:
        iou, missed, extra, (r, c) = best_match_glyph(g, arr_k, used)
        gh, gw = g.shape
        used[r : r + gh, c : c + gw] |= g
        ious.append(iou)
        tot_missed += missed
        tot_extra += extra
        if iou == 1.0:
            exact_cnt += 1
        else:
            imperfect.append({"char": ch, "iou": round(iou, 3), "missed": missed, "extra": extra})

    bg_fp = int((arr_k & (~used)).sum())
    res = {
        "id": bm["id"],
        "glyphs": len(glyphs),
        "exact": exact_cnt,
        "mean_iou": round(float(np.mean(ious)), 4),
        "missed_px": tot_missed,
        "extra_px": tot_extra,
        "bg_fp": bg_fp,
        "polarity_ok": info_k["rectification"]["polarity"] == bm["polarity"],
        "imperfect": sorted(imperfect, key=lambda d: d["iou"]),
    }

    if run_auto:
        out_auto = out_root / bm["id"] / "auto"
        info_a, _ = run_scan(img_path, out_auto, "auto", bm["mode"], None, None)
        res["auto_cols"] = info_a["rectification"]["cols"]
        res["auto_rows"] = info_a["rectification"]["rows"]
        res["gt_cols"] = bm["cols"]
        res["gt_rows"] = bm["rows"]
    return res


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluate rectify_and_scan_plate.py on ground-truth fonts.")
    p.add_argument("--plates", nargs="*", default=None, help="Subset of benchmark IDs to run")
    p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--out-dir", type=Path, default=Path("/tmp/digitizer_eval_out"))
    p.add_argument("--no-auto", action="store_true", help="Skip Mode B (auto-detect cols/rows)")
    args = p.parse_args()

    selected = [b for b in BENCHMARKS if args.plates is None or b["id"] in args.plates]
    results = []
    for bm in selected:
        if not bm["sheet"].exists() or not bm["boxes"].exists():
            print(f"[SKIP] {bm['id']}: ground-truth files missing")
            continue
        r = evaluate_plate(bm, args.cache_dir, args.out_dir, run_auto=not args.no_auto)
        results.append(r)

    print("\n=== Digitizer Evaluation Summary ===")
    print(f"{'Preset':30s} | {'Exact':7s} | {'MeanIoU':7s} | {'Miss':4s} | {'Extra':5s} | {'BG_FP':5s} | {'AutoGrid'}")
    print("-" * 88)
    for r in results:
        auto_str = (
            f"{r['auto_cols']}x{r['auto_rows']} (gt {r['gt_cols']}x{r['gt_rows']})"
            if "auto_cols" in r
            else "skipped"
        )
        print(
            f"{r['id']:30s} | {r['exact']:2d}/{r['glyphs']:2d}   | {r['mean_iou']:.4f}  | "
            f"{r['missed_px']:4d} | {r['extra_px']:5d} | {r['bg_fp']:5d} | {auto_str}"
        )
        if r["imperfect"]:
            top = ", ".join(f"{d['char']}(-{d['missed']}/+{d['extra']})" for d in r["imperfect"][:8])
            print(f"   imperfect: {top}" + (" ..." if len(r["imperfect"]) > 8 else ""))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "eval_results.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
