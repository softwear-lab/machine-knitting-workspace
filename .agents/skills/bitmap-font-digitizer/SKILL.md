---
name: bitmap-font-digitizer
description: >-
  Digitizes scanned vintage cross-stitch, filet crochet, or embroidery alphabet
  plates (single or multi-plate split sets like A–M + N–Z) from local folders or
  Google Drive into bit-exact 1-bit bitmap font presets for bitmap-alphabet-chart,
  with exact major-grid deskewing, two-color separation, wide-window gridline
  subtraction, optional non-boldening hairline extraction, mandatory 2-step visual
  review, and dual-repo installation with source and license metadata. Use whenever
  the user asks to turn scanned alphabet/numeral chart images into reusable fonts
  for bitmap-alphabet-chart.
---

# Vintage Bitmap Font Digitizer

End-to-end deterministic pipeline for converting scanned historical alphabet/numeral
plates into bit-exact built-in font presets for `bitmap-alphabet-chart` (never using
generative image AI).

> **Hard Rules**:
> 1. **Never use `generate_image`**. Every glyph pixel must come from the scanned 1-bit
>    grid (or verbatim source-pixel composites for diacritics / missing letters) and
>    pass `verified_bit_exact: true`.
> 2. Follow the **two-step interactive review loop** for every font: show all
>    available characters and ask for improvements FIRST, then ask whether to add
>    to existing fonts (with complete source & license metadata).
> 3. Never stage or commit unrelated workspace changes (such as `tools/sync_tokens.py`),
>    and only commit/push when requested.

## Bundled Helper Scripts

- [`scripts/rectify_and_scan_plate.py`](./scripts/rectify_and_scan_plate.py): Deskews and locks onto exact `(cols × rows)` major 10-stitch gridlines, applies wide-window (`251 px`) local gridline subtraction + red/blue separation (or combined ink), wraps in a 1-cell solid black border ring (`(cols+2) × (rows+2)`), scans via `punchcard_chart_scanner.py --no-auto-tune`, optionally runs the 2-layer non-boldening hairline skeleton pass (`--hairlines`), and renders visual cell overlays.
- [`scripts/install_font_preset.py`](./scripts/install_font_preset.py): Installs a verified 1-bit sheet, inclusive `glyph_boxes.json`, preview PNG, and full source/license metadata into both `machine-knitting-workspace/tools/fonts/<id>/` and `bitmap-alphabet-chart/` (`previews/`, `fonts-data.js`, `index.html`, `README.md`), then runs `tests/test_alphabet.py`.

## Step 0: Intake Queue & Plate Grouping

1. Maintain a resumable progress tracker at `<scratch>/font_intake/progress.json`
   recording `added`, `skipped`, and `deferred` (fonts postponed to revisit at the end).
2. Inspect upcoming source PNGs with `view_file` before scanning:
   - **Skip** non-alphabet mottos, dated samplers, single monograms, and source plates
     already present as built-in presets (e.g., *Priscilla Juniors' Cross Stitch Book*).
   - **Group multi-plate split alphabets** into one complete font before packing
     (e.g., `A–M` + `N–Z`, `A–P` + `Q–Z`, or 3-plate `A–H` / `I–Q` / `R–Z`).
   - Identify ink structure:
     - **Monochrome**: single plane (`--mode combined`).
     - **Alternating two-color letters** (e.g., red/blue Dillmont plates): `--mode split`
       to keep red and blue planes separate and eliminate italic horizontal neighbor overlap.
     - **Two-color-per-letter** (e.g., red scroll + blue leaf medallions, or floral accents):
       `--mode combined` (or offer single-color vs full-color options when decorative
       accents are optional).

## Step 1: Exact Grid Rectification & Border-Ring Scan

Run `scripts/rectify_and_scan_plate.py`:

```bash
python3 <skill_dir>/scripts/rectify_and_scan_plate.py \
  --image "<source_plate.png>" \
  --cols 170 --rows 100 \
  --mode split \
  --coverage 30 \
  --out-dir "<scratch>/font_intake/<tag>" \
  --prefix "<tag>"
```

What the script does automatically:
1. **Deskew & Major-Grid Lock**: Searches fine rotation (`-1.2°..+1.2°`) maximizing
   65th-percentile profile std, then fits `cols + 1` × `rows + 1` gridlines with `1.5×`
   weight on major 10-stitch lines. Verify `x_phase` and `y_phase` minima sit cleanly
   at `0` with strong contrast (`delta >= 15–70`).
2. **Color & Gridline Separation** (at `10×10` subpixels per cell):
   - **Red ink**: `(R - G > 44) & (R > 130)` (loosen `--red-rg` slightly for pale pink).
   - **Blue/charcoal ink**: Wide **`251 px`, 65th-percentile** 1D local gridline
     subtraction (`drop_r = min(r_h, r_v) - r_ch > 42`) OR dark blue-black
     `(R < 105) & (R - B < 30)`, filtered with `3×3` neighbor count `nb >= 4` to drop
     1-px gridline ticks without absorbing long horizontal/vertical bars (`F` top bar,
     `O`/`Q` verticals).
3. **Border-Ring Corner Lock**: Places the `10×10` binary ink mask inside a solid
   1-cell (`10 px`) black border ring + `30 px` white outer margin, scans via
   `punchcard_chart_scanner.py --type filet --cols (C+2) --rows (R+2) --no-auto-tune`,
   and strips the 1-px border (`arr[1:-1, 1:-1]`). Guarantees **0.00 px phase drift**.
4. **Optional Two-Layer Hairline Pass (`--hairlines`)**: When a plate mixes bold
   cross-stitches with thin diagonal backstitch lines, keeps bold cells at crisp `35%`
   coverage, skeletonizes the gridline-subtracted high-res ink mask, excludes bold cells
   dilated by a `2–3` subpixel bleed halo, prunes short corner spurs, and keeps only
   hairline cells 8-connected to bold strokes.
5. **Visual Overlay Check**: Always inspect `<prefix>_overlay.png` with `view_file`
   before segmenting to confirm zero phase drift, zero missing strokes, and zero stray
   specks.

## Step 2: Clean Segmentation, Packing & Missing/Composite Glyphs

1. **Segment glyphs without clipping overhangs**:
   - On alternating red/blue plates, segment each color plane separately.
   - For multi-part letters with horizontal medallion/dot gaps (e.g., Rococo leaf stems),
     use **vertical-only dilation** (`np.ones((3..5, 1))`) so intra-letter segments join
     without bridging horizontally adjacent letters.
   - Never slice across neighboring glyphs with blunt vertical cuts; extract clean 2D
     masks and untangle nested/overlapping flourishes explicitly (inspect zoomed crops).
2. **Pack onto a clean non-overlapping 1-bit sheet (`sheet.png` -> `sheet.pbm`)**:
   - Leave `4 px` horizontal and vertical gaps between packed glyphs.
   - Record **inclusive** coordinates in `glyph_boxes.json`:
     `x1 = x0 + w - 1`, `y1 = y0 + h - 1`, `baseline = base_excl - 1`.
   - Preserve true relative ascenders and descenders (e.g., `Q`/`Z`/`7`/`9` descenders,
     `F`/`T` top flourish tips).
3. **Missing letters & diacritics (only when requested or offered)**:
   - Historical 24-letter sets omitting `J`: alias `"J"` to `"I"`'s exact box in
     `glyph_boxes.json`.
   - Missing letters (e.g., `Y`) or Polish diacritics (`Ą Ć Ę Ł Ń Ó Ś Ź Ż` /
     `ą ć ę ł ń ó ś ź ż`): construct deterministically from verbatim source pixel
     motifs, and show side-by-side zoomed comparisons for tricky letters (`Ł`, `Ą`, `Ę`,
     or refined glyphs like `F`).

## Step 3: Mandatory Two-Step User Review

1. Delete any prior specimen output folder (so stale width-tagged PNGs are never picked up)
   and run `bitmap_alphabet_chart.py compose` with all available characters. Confirm
   `"verified_bit_exact": true`.
2. Visually inspect BOTH `*_chart.png` and `*_gauge_chart.png` with `view_file`.
3. Copy the original source plate(s) and specimen charts into `<artifact_dir>` and write
   `font_review_<idx>_<preset_id>.md` with `UserFacing: true, RequestFeedback: true`,
   including:
   - Available characters, metrics, scanner settings, and full **source + license** info
   - 1:1 stitch specimen, knitted gauge preview, and original source plate(s)
4. **Step 1 prompt**: Ask the user if any glyph improvements, alternate swaps, missing
   letter aliases/composites, or Polish diacritics are wanted. Iterate until approved
   (or record in `progress.json["deferred"]` if postponed to revisit at the end).
5. **Step 2 prompt**: Once approved, ask whether to add the font to the existing built-in
   fonts (or proceed directly if the user already confirmed adding).

## Step 4: Dual-Repo Installation & Verification

When approved to add, run `scripts/install_font_preset.py`:

```bash
python3 <skill_dir>/scripts/install_font_preset.py \
  --preset-id "<preset-id>" \
  --label "<Display Label>" \
  --card-meta "<e.g. A–Z · 28 rows>" \
  --table-chars "<e.g. \`A–Z\`>" \
  --table-pl "—" \
  --table-metrics "<e.g. 28 cap · 3 desc>" \
  --sheet "<sheet.png>" \
  --boxes "<boxes.json>" \
  --preview "<specimen_chart.png>" \
  --meta-json "<meta.json>" \
  --readme-blurb "<1-sentence source blurb for README.md>"
```

The installer:
1. Saves `sheet.pbm` (true 1-bit PBM), `glyph_boxes.json` (with `_meta`), and
   `preview.png` into `machine-knitting-workspace/tools/fonts/<preset_id>/`.
2. Copies `previews/<preset_id>.png` and updates `fonts-data.js` (preserving its line-1
   comment header), `index.html`, and `README.md` in `bitmap-alphabet-chart/`.
3. Runs `python3 bitmap-alphabet-chart/tests/test_alphabet.py` and verifies the preset
   appears cleanly in `bitmap_alphabet_chart.py list-fonts`.
4. Only commit and push when explicitly asked; stage strictly the new font files and
   app updates (leave unrelated edits like `tools/sync_tokens.py` untouched).
