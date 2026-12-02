#!/usr/bin/env python3
"""Brother KH-930 + KR-850 pattern chart preparation and validation CLI.

Supports:
  - analyze: Inspect image dimensions, 200-needle KH-930 width limit, colors, and Fair Isle float runs.
  - prep:    Resize, dither (none/floyd/atkinson), invert, mirror, tile, export 1-bit PNG/BMP,
             gauge-aspect preview PNG, and grid SVG.
  - dbj-sep: Generate 2-to-4 color Double-Bed Jacquard (DBJ) color separations for KR-850.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image
import svgwrite

KH930_MAX_NEEDLES = 200


def atkinson_dither(gray: np.ndarray) -> np.ndarray:
    """Apply Atkinson error-diffusion dithering to a 2D float array in [0, 255]."""
    arr = gray.astype(np.float64).copy()
    h, w = arr.shape
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            old = arr[y, x]
            new = 255.0 if old >= 128.0 else 0.0
            out[y, x] = 1 if new == 0.0 else 0  # 1 = dark/selected pixel
            err = (old - new) / 8.0
            for dx, dy in ((1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    arr[ny, nx] += err
    return out


def to_binary_grid(img: Image.Image, dither: str = "none", threshold: int = 128) -> np.ndarray:
    """Convert PIL Image to binary uint8 grid where 1 = black/selected, 0 = white/background."""
    gray = img.convert("L")
    if dither == "floyd":
        bw = gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
        arr = np.array(bw, dtype=np.uint8)
        return (arr == 0).astype(np.uint8)
    if dither == "atkinson":
        return atkinson_dither(np.array(gray))
    arr = np.array(gray)
    return (arr < threshold).astype(np.uint8)


def max_float_runs(grid: np.ndarray) -> Tuple[int, int, List[Tuple[int, int, int]]]:
    """Compute max consecutive run lengths for 0-pixels and 1-pixels across rows.

    Returns (max_run_0, max_run_1, list_of_(row_1based_from_bottom, value, length)_over_5).
    """
    h, w = grid.shape
    max_0 = 0
    max_1 = 0
    long_floats: List[Tuple[int, int, int]] = []
    for y in range(h):
        row = grid[y]
        run_val = int(row[0])
        run_len = 1
        for x in range(1, w):
            v = int(row[x])
            if v == run_val:
                run_len += 1
            else:
                if run_val == 0:
                    max_0 = max(max_0, run_len)
                else:
                    max_1 = max(max_1, run_len)
                if run_len > 5:
                    long_floats.append((h - y, run_val, run_len))
                run_val = v
                run_len = 1
        if run_val == 0:
            max_0 = max(max_0, run_len)
        else:
            max_1 = max(max_1, run_len)
        if run_len > 5:
            long_floats.append((h - y, run_val, run_len))
    return max_0, max_1, long_floats


def export_grid_svg(grid: np.ndarray, out_path: Path, cell_w: float = 12.0, cell_h: float = 9.0) -> None:
    """Export a 1-bit stitch chart as a numbered Brother-style SVG grid (bottom-up rows)."""
    h, w = grid.shape
    margin_l, margin_r, margin_t, margin_b = 36, 16, 16, 32
    svg_w = margin_l + w * cell_w + margin_r
    svg_h = margin_t + h * cell_h + margin_b
    dwg = svgwrite.Drawing(str(out_path), size=(f"{svg_w}px", f"{svg_h}px"))
    dwg.add(dwg.rect((0, 0), (svg_w, svg_h), fill="white"))

    for y in range(h):
        for x in range(w):
            fill = "#111111" if grid[y, x] else "#ffffff"
            dwg.add(
                dwg.rect(
                    (margin_l + x * cell_w, margin_t + y * cell_h),
                    (cell_w, cell_h),
                    fill=fill,
                    stroke="#cccccc",
                    stroke_width=0.5,
                )
            )

    # Bold guide lines every 5 stitches/rows (Brother Mylar / chart style)
    for x in range(0, w + 1, 5):
        lx = margin_l + x * cell_w
        dwg.add(dwg.line((lx, margin_t), (lx, margin_t + h * cell_h), stroke="#666666", stroke_width=1.0))
        if x < w:
            dwg.add(dwg.text(str(x + 1), insert=(lx + 2, margin_t + h * cell_h + 14), font_size="9px", fill="#333"))
    for r in range(0, h + 1, 5):
        ly = margin_t + (h - r) * cell_h
        dwg.add(dwg.line((margin_l, ly), (margin_l + w * cell_w, ly), stroke="#666666", stroke_width=1.0))
        if r > 0:
            dwg.add(dwg.text(str(r), insert=(4, ly + cell_h * 0.7), font_size="9px", fill="#333"))

    dwg.save()


def save_1bit_image(grid: np.ndarray, out_path: Path) -> None:
    """Save binary grid (1=black, 0=white) as 1-bit PNG or BMP."""
    img = Image.fromarray(((1 - grid) * 255).astype(np.uint8), mode="L").convert("1", dither=Image.Dither.NONE)
    img.save(out_path)


def save_gauge_preview(grid: np.ndarray, out_path: Path, stitch_to_row_ratio: float = 1.35, scale: int = 8) -> None:
    """Render a gauge-proportion preview (typical standard-gauge stitches are wider than tall)."""
    h, w = grid.shape
    pw = max(1, int(round(w * scale * stitch_to_row_ratio)))
    ph = max(1, int(round(h * scale)))
    img = Image.fromarray(((1 - grid) * 255).astype(np.uint8), mode="L")
    img.resize((pw, ph), resample=Image.Resampling.NEAREST).save(out_path)


def cmd_analyze(args: argparse.Namespace) -> int:
    img = Image.open(args.image)
    w, h = img.size
    rgb_arr = np.array(img.convert("RGB")).reshape(-1, 3)
    unique_colors = int(len(np.unique(rgb_arr, axis=0)))
    grid = to_binary_grid(img, dither="none", threshold=args.threshold)
    max_0, max_1, long_floats = max_float_runs(grid)
    est_bytes = ((w + 7) // 8) * h

    print(f"File: {args.image}")
    print(f"Dimensions: {w} stitches wide x {h} rows high ({w * h} total stitches)")
    print(f"KH-930 200-needle check: {'OK' if w <= KH930_MAX_NEEDLES else f'EXCEEDS 200 NEEDLES ({w})'}")
    print(f"Unique RGB colors: {unique_colors}")
    print(f"Approx. raw 1-bit pattern payload: {est_bytes} bytes")
    print(f"Max float runs (1-bit): white(bg)={max_0}, black(fg)={max_1}")
    if long_floats:
        print(f"WARNING: {len(long_floats)} float run(s) > 5 stitches (consider DBJ on KR-850 or catching floats).")
        for row_num, val, length in long_floats[:10]:
            label = "black" if val == 1 else "white"
            print(f"  - Knit row {row_num} (bottom-up): {length} consecutive {label} stitches")
        if len(long_floats) > 10:
            print(f"  ... and {len(long_floats) - 10} more")
    else:
        print("Fair Isle float check (<=5 sts): OK")
    return 0


def cmd_prep(args: argparse.Namespace) -> int:
    img = Image.open(args.image)
    orig_w, orig_h = img.size
    target_w = args.width or orig_w
    target_h = args.height
    if target_h is None:
        if args.width:
            # Adjust height for knit stitch aspect ratio if requested
            target_h = max(1, int(round(orig_h * (target_w / orig_w) * args.aspect_compensate)))
        else:
            target_h = orig_h

    if (target_w, target_h) != (orig_w, orig_h):
        resample = Image.Resampling.NEAREST if args.dither == "none" else Image.Resampling.LANCZOS
        img = img.resize((target_w, target_h), resample=resample)

    grid = to_binary_grid(img, dither=args.dither, threshold=args.threshold)
    if args.invert:
        grid = 1 - grid
    if args.mirror:
        grid = np.fliplr(grid)
    if args.tile_x > 1 or args.tile_y > 1:
        grid = np.tile(grid, (args.tile_y, args.tile_x))

    h, w = grid.shape
    if w > KH930_MAX_NEEDLES:
        print(f"WARNING: Output width {w} exceeds KH-930 maximum of {KH930_MAX_NEEDLES} needles!", file=sys.stderr)

    out_path = Path(args.output)
    save_1bit_image(grid, out_path)
    print(f"Wrote 1-bit KH-930 chart: {out_path} ({w}x{h})")

    if args.preview:
        save_gauge_preview(grid, Path(args.preview), stitch_to_row_ratio=args.preview_aspect)
        print(f"Wrote gauge preview: {args.preview}")
    if args.svg:
        export_grid_svg(grid, Path(args.svg))
        print(f"Wrote SVG stitch chart: {args.svg}")

    max_0, max_1, long_floats = max_float_runs(grid)
    print(f"Max float runs: white={max_0}, black={max_1} | floats > 5 sts: {len(long_floats)}")
    if not args.mirror:
        print("Reminder: Brother KH-930 mirrors custom patterns horizontally depending on upload method; verify orientation for text/asymmetric motifs.")
    return 0


def cmd_dbj_sep(args: argparse.Namespace) -> int:
    """Color-separate a 2-to-4 color design image for KR-850 Double-Bed Jacquard."""
    img = Image.open(args.image).convert("RGB")
    if args.colors < 2 or args.colors > 4:
        print("Error: --colors must be between 2 and 4.", file=sys.stderr)
        return 1

    quant = img.quantize(colors=args.colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette_raw = quant.getpalette() or []
    indices = np.array(quant, dtype=np.uint8)
    h, w = indices.shape

    # Order palette indices from lightest (background/C1) to darkest
    colors_rgb = [
        (palette_raw[i * 3], palette_raw[i * 3 + 1], palette_raw[i * 3 + 2])
        for i in range(args.colors)
    ]
    order = sorted(range(args.colors), key=lambda i: 0.299 * colors_rgb[i][0] + 0.587 * colors_rgb[i][1] + 0.114 * colors_rgb[i][2], reverse=True)
    remap = {old: new for new, old in enumerate(order)}
    remapped = np.vectorize(remap.get)(indices)

    rows_out: List[np.ndarray] = []
    if args.mode == "krc" and args.colors == 2:
        # Native KH-930 KRC takes an unseparated 2-color bitmap (1 = pattern/C2, 0 = bg/C1)
        sep_grid = (remapped == 1).astype(np.uint8)
        note = "Native KH-930 KRC mode: load directly and press KRC on console (no manual row separation needed)."
    elif args.mode == "pairs":
        # Method A: 2 consecutive knit passes per color per design row (color change every 2 rows)
        for y in range(h):
            for c in range(args.colors):
                mask = (remapped[y] == c).astype(np.uint8)
                rows_out.append(mask)
                rows_out.append(mask)
        sep_grid = np.vstack(rows_out)
        note = f"Method A (pairs): {args.colors * 2} passes per design row; change color every 2 rows on left (KRC OFF on console)."
    else:
        # Single-pass separation (for Double Length key or 2-row alternation with color changer)
        for y in range(h):
            for c in range(args.colors):
                rows_out.append((remapped[y] == c).astype(np.uint8))
        sep_grid = np.vstack(rows_out)
        note = f"Method C (single): {args.colors} separated rows per design row; use Double Length key on KH-930 if changing color every 2 rows (KRC OFF)."

    if args.mirror:
        sep_grid = np.fliplr(sep_grid)

    out_path = Path(args.output)
    save_1bit_image(sep_grid, out_path)
    sh, sw = sep_grid.shape
    print(f"Wrote DBJ chart: {out_path} ({sw} sts x {sh} rows from {w}x{h} source, {args.colors} colors)")
    print(f"Mode: {args.mode} — {note}")
    print("KR-850 checklist: P-H=H, Rack=5, even number of ribber needles for lili birdseye backing, main carriage KC + both PART buttons.")
    for idx, old_i in enumerate(order, start=1):
        r, g, b = colors_rgb[old_i]
        print(f"  Color {idx}: RGB({r}, {g}, {b})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Brother KH-930 + KR-850 chart preparation utility")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="Analyze image dimensions, KH-930 needle limits, and Fair Isle floats")
    pa.add_argument("image", help="Input image path")
    pa.add_argument("--threshold", type=int, default=128)
    pa.set_defaults(func=cmd_analyze)

    pp = sub.add_parser("prep", help="Prepare a 1-bit KH-930 pattern PNG/BMP (+ optional gauge preview and SVG)")
    pp.add_argument("image", help="Input image path")
    pp.add_argument("-o", "--output", required=True, help="Output 1-bit PNG/BMP path")
    pp.add_argument("--width", type=int, help="Target stitch width (<=200)")
    pp.add_argument("--height", type=int, help="Target row height")
    pp.add_argument("--aspect-compensate", type=float, default=1.0, help="Multiply auto-height by stitch/row gauge ratio (e.g. 1.35)")
    pp.add_argument("--dither", choices=["none", "floyd", "atkinson"], default="none")
    pp.add_argument("--threshold", type=int, default=128)
    pp.add_argument("--invert", action="store_true", help="Swap black and white pixels")
    pp.add_argument("--mirror", action="store_true", help="Mirror horizontally for KH-930 orientation")
    pp.add_argument("--tile-x", type=int, default=1, help="Repeat horizontally N times")
    pp.add_argument("--tile-y", type=int, default=1, help="Repeat vertically N times")
    pp.add_argument("--preview", help="Optional gauge-proportion preview PNG path")
    pp.add_argument("--preview-aspect", type=float, default=1.35, help="Stitch width/height ratio for preview")
    pp.add_argument("--svg", help="Optional numbered SVG stitch grid path")
    pp.set_defaults(func=cmd_prep)

    pd = sub.add_parser("dbj-sep", help="Separate a 2-4 color image for KR-850 Double-Bed Jacquard")
    pd.add_argument("image", help="Input color image path")
    pd.add_argument("-o", "--output", required=True, help="Output 1-bit PNG/BMP path")
    pd.add_argument("--colors", type=int, default=2, help="Number of colors (2-4)")
    pd.add_argument("--mode", choices=["krc", "pairs", "single"], default="krc")
    pd.add_argument("--mirror", action="store_true", help="Mirror horizontally")
    pd.set_defaults(func=cmd_dbj_sep)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
