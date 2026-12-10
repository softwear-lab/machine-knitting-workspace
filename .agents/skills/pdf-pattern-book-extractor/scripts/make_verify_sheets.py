#!/usr/bin/env python3
"""Build labeled thumbnail contact sheets covering 100% of PNGs in a charts/ directory."""

import argparse
import glob
import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps


def build_sheets(charts_dir: str, out_dir: str, cols: int, rows: int, tile_w: int, tile_h: int, prefix: str) -> int:
    files = sorted(glob.glob(os.path.join(charts_dir, "*.png")))
    if not files:
        raise SystemExit(f"No PNG files found in {charts_dir}")

    # Clean stale verify sheets with the same prefix so counts always match current charts/
    for old in glob.glob(os.path.join(out_dir, f"{prefix}_*.png")):
        os.remove(old)

    os.makedirs(out_dir, exist_ok=True)
    per_sheet = cols * rows
    num_sheets = math.ceil(len(files) / per_sheet)
    label_h = 34
    pad = 12
    cell_w = tile_w + pad
    cell_h = tile_h + label_h + pad
    font = ImageFont.load_default()

    for s_idx in range(num_sheets):
        batch = files[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        sheet_rows = math.ceil(len(batch) / cols)
        sheet = Image.new("RGB", (cols * cell_w + pad, sheet_rows * cell_h + pad), (242, 242, 242))
        draw = ImageDraw.Draw(sheet)

        for i, fp in enumerate(batch):
            r, c = divmod(i, cols)
            x0 = pad + c * cell_w
            y0 = pad + r * cell_h
            draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_h + label_h], fill=(255, 255, 255), outline=(190, 190, 190))

            with Image.open(fp) as im:
                orig_w, orig_h = im.size
                rgb = im.convert("RGB")
                thumb = ImageOps.contain(rgb, (tile_w - 8, tile_h - 8), Image.Resampling.LANCZOS)

            tx = x0 + (tile_w - thumb.width) // 2
            ty = y0 + (tile_h - thumb.height) // 2
            sheet.paste(thumb, (tx, ty))

            name = os.path.basename(fp)
            if len(name) > 42:
                name = name[:20] + "..." + name[-19:]
            draw.text((x0 + 4, y0 + tile_h + 2), name, fill=(20, 20, 20), font=font)
            draw.text((x0 + 4, y0 + tile_h + 16), f"{orig_w}x{orig_h}px", fill=(90, 90, 90), font=font)

        out_path = os.path.join(out_dir, f"{prefix}_{s_idx + 1:02d}.png")
        sheet.save(out_path, "PNG")
        print(f"Wrote {out_path} ({len(batch)} charts)")

    print(f"Total: {len(files)} charts across {num_sheets} verification sheet(s).")
    return num_sheets


def main() -> None:
    parser = argparse.ArgumentParser(description="Build labeled verification contact sheets for extracted chart PNGs.")
    parser.add_argument("--charts-dir", required=True, help="Directory containing cropped chart PNG files.")
    parser.add_argument("--out-dir", required=True, help="Directory where verify_sheet_XX.png files will be saved.")
    parser.add_argument("--cols", type=int, default=4, help="Columns per sheet (default: 4).")
    parser.add_argument("--rows", type=int, default=5, help="Rows per sheet (default: 5).")
    parser.add_argument("--tile-w", type=int, default=360, help="Thumbnail box width in pixels (default: 360).")
    parser.add_argument("--tile-h", type=int, default=300, help="Thumbnail box height in pixels (default: 300).")
    parser.add_argument("--prefix", default="verify_sheet", help="Output filename prefix (default: verify_sheet).")
    args = parser.parse_args()
    build_sheets(args.charts_dir, args.out_dir, args.cols, args.rows, args.tile_w, args.tile_h, args.prefix)


if __name__ == "__main__":
    main()
