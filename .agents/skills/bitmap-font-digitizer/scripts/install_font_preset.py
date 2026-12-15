#!/usr/bin/env python3
"""Install a verified 1-bit bitmap font preset into both:
  1. softwear-lab/machine-knitting-workspace/tools/fonts/<preset_id>/
  2. softwear-lab/bitmap-alphabet-chart/ (previews/, fonts-data.js, index.html, README.md)

Preserves the line-1 comment header of fonts-data.js, verifies inclusive boxes
via bitmap_alphabet_chart.py, and runs bitmap-alphabet-chart/tests/test_alphabet.py.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

WS_ROOT = Path("/home/antigravity/softwear-lab/machine-knitting-workspace")
APP_ROOT = Path("/home/antigravity/softwear-lab/bitmap-alphabet-chart")


def update_index_html(index_path: Path, preset_id: str, label: str, card_meta: str) -> None:
    text = index_path.read_text(encoding="utf-8")
    if f'data-font="{preset_id}"' in text:
        print(f"[index.html] Preset {preset_id} already present, skipping card insert.")
        return
    card = (
        f'              <button type="button" class="font-card" data-font="{preset_id}" aria-pressed="false">\n'
        f'                <span class="font-card-name">{html.escape(label, quote=False)}</span>\n'
        f'                <span class="font-card-meta">{html.escape(card_meta, quote=False)}</span>\n'
        f'              </button>\n'
    )
    anchor = '            </div>\n\n            <div class="align-row">'
    if anchor not in text:
        raise RuntimeError("Could not locate font-selector closing anchor in index.html")
    index_path.write_text(text.replace(anchor, card + anchor, 1), encoding="utf-8")


def update_readme(
    readme_path: Path,
    preset_id: str,
    label: str,
    total_fonts: int,
    table_chars: str,
    table_pl: str,
    table_metrics: str,
    readme_blurb: str,
) -> None:
    text = readme_path.read_text(encoding="utf-8")
    # Update total font count in Features line
    text = re.sub(
        r"-\s+\*\*\d+\s+bit-exact built-in bitmap fonts\*\*",
        f"- **{total_fonts} bit-exact built-in bitmap fonts**",
        text,
        count=1,
    )
    # Add table row if not present (keep Built-in Bitmap Fonts table contiguous)
    if f"| `{preset_id}` |" not in text:
        row = f"| `{preset_id}` | **{label}** | {table_chars} | {table_pl} | {table_metrics} |\n"
        m = re.search(r"\r?\n(?:[ \t]*\r?\n)*(?=### Script Italic 11)", text)
        if m is None:
            raise RuntimeError("Could not locate Built-in Bitmap Fonts table end in README.md")
        text = text[: m.start()] + "\n" + row + "\n" + text[m.end() :]

    # Add specimen section if not present (deduplicate by preset ID)
    sec_hdr = f"### {label} (`{preset_id}`)"
    if not re.search(rf"^### [^\n]*\(`{re.escape(preset_id)}`\)", text, re.M):
        section = (
            f"{sec_hdr}\n"
            f"{readme_blurb}\n\n"
            f"![{label} specimen](previews/{preset_id}.png)"
        )
        m_src = re.search(r"\r?\n(?:[ \t]*\r?\n)*(?=## Font Sources & License)", text)
        if m_src is None:
            raise RuntimeError("Could not locate Font Sources & License section in README.md")
        text = text[: m_src.start()] + "\n\n" + section + "\n\n" + text[m_src.end() :]

    readme_path.write_text(text, encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Install verified bitmap font preset into workspace and web app.")
    p.add_argument("--preset-id", required=True)
    p.add_argument("--label", required=True, help="Display label in UI & README")
    p.add_argument("--card-meta", required=True, help="Short UI card subtitle, e.g. 'A–Z · 28 rows'")
    p.add_argument("--table-chars", required=True, help="Markdown cell for README Characters column")
    p.add_argument("--table-pl", default="—", help="Markdown cell for README Polish Diacritics column")
    p.add_argument("--table-metrics", required=True, help="Markdown cell for README Height Metrics column")
    p.add_argument("--sheet", required=True, type=Path, help="Clean non-overlapping 1-bit sheet PNG/PBM")
    p.add_argument("--boxes", required=True, type=Path, help="Inclusive glyph_boxes.json")
    p.add_argument("--preview", required=True, type=Path, help="Specimen *_chart.png")
    p.add_argument("--meta-json", required=True, type=Path, help="JSON file containing _meta dictionary")
    p.add_argument("--readme-blurb", required=True, help="Source/description sentence for README specimen")
    p.add_argument("--skip-tests", action="store_true")
    args = p.parse_args()

    sys.path.insert(0, str(WS_ROOT / "tools"))
    import bitmap_alphabet_chart as bac

    ws_font_dir = WS_ROOT / "tools/fonts" / args.preset_id
    ws_font_dir.mkdir(parents=True, exist_ok=True)

    # 1. Convert & save sheet.pbm
    im = Image.open(args.sheet).convert("1")
    im.save(ws_font_dir / "sheet.pbm")
    w, h = im.size

    # 2. Merge _meta + inclusive glyph boxes
    meta = json.loads(args.meta_json.read_text(encoding="utf-8"))
    meta["name"] = args.preset_id
    meta["sheet_size"] = [w, h]
    raw_boxes = json.loads(args.boxes.read_text(encoding="utf-8"))
    raw_boxes.pop("_meta", None)
    full_boxes = {"_meta": meta}
    full_boxes.update(raw_boxes)
    (ws_font_dir / "glyph_boxes.json").write_text(
        json.dumps(full_boxes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 3. Copy preview PNG into both repos
    shutil.copy(args.preview, ws_font_dir / "preview.png")
    shutil.copy(args.preview, APP_ROOT / "previews" / f"{args.preset_id}.png")

    # 4. Load verbatim glyphs via bitmap_alphabet_chart & update fonts-data.js preserving header
    arr, _ = bac.load_binary_source(ws_font_dir / "sheet.pbm")
    glyph_map, _ = bac.build_glyph_map(arr, glyph_boxes_path=ws_font_dir / "glyph_boxes.json")

    fonts_js_path = APP_ROOT / "fonts-data.js"
    raw_js = fonts_js_path.read_text(encoding="utf-8")
    marker = "window.BITMAP_FONTS = "
    pos = raw_js.index(marker)
    header = raw_js[:pos]
    json_str = raw_js[pos + len(marker) :].strip().rstrip(";")
    fonts_db = json.loads(json_str)

    glyphs_entry = {
        ch: {
            "w": int(g["w"]),
            "h": int(g["h"]),
            "topRel": int(g["top_rel"]),
            "botRel": int(g["bot_rel"]),
            "rows": ["".join("1" if px else "0" for px in row) for row in g["bmp"]],
        }
        for ch, g in glyph_map.items()
    }
    fonts_db[args.preset_id] = {
        "name": args.preset_id,
        "meta": meta,
        "glyphs": glyphs_entry,
    }
    fonts_js_path.write_text(
        header + marker + json.dumps(fonts_db, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    total_fonts = len(fonts_db)
    print(f"Installed {args.preset_id}: {len(glyphs_entry)} glyphs, total presets = {total_fonts}")

    # 5. Update index.html & README.md
    update_index_html(APP_ROOT / "index.html", args.preset_id, args.label, args.card_meta)
    update_readme(
        APP_ROOT / "README.md",
        args.preset_id,
        args.label,
        total_fonts,
        args.table_chars,
        args.table_pl,
        args.table_metrics,
        args.readme_blurb,
    )

    # 6. Verify with Playwright test suite
    if not args.skip_tests:
        res = subprocess.run(
            [sys.executable, str(APP_ROOT / "tests/test_alphabet.py")],
            cwd=str(APP_ROOT),
        )
        if res.returncode != 0:
            raise SystemExit(res.returncode)


if __name__ == "__main__":
    main()
