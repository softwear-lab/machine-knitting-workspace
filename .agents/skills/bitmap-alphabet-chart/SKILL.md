---
name: bitmap-alphabet-chart
description: Deterministically segments a 1-bit monochrome alphabet bitmap image (or uses a saved built-in font preset such as `script-italic-11` or `crossbar-lower-11`) and typesets words or multi-line text into bit-exact 1-bit PNG stitch charts, horizontally mirrored KH-930 transfer bitmaps, numbered Brother-style PNG/SVG grids, and knitted gauge-aspect previews without using generative image AI. Use whenever the user asks to compose a word, name, label, or phrase into a binary map or knitting/cross-stitch chart — either from a user-provided 1-bit binary alphabet image or using a saved font preset.
---

# Bitmap Alphabet Chart Typesetter

Use `tools/bitmap_alphabet_chart.py` (also on `PATH` as `bitmap_alphabet_chart.py`) to deterministically extract glyphs from a **1-bit monochrome alphabet image** — or load a **saved built-in font preset** — and compose words or multi-line text into **100% bit-exact binary stitch charts** ready for Brother KH-930 / KR-850 machine knitting, cross-stitch, or pixel-art workflows.

> **Hard Rule**: **Never use generative image AI** (`generate_image`). Every glyph pixel must be copied verbatim from the source 1-bit bitmap and verified bit-for-bit.

## Saved Built-in Fonts (`tools/fonts/`)

- **`script-italic-11`** (`tools/fonts/script-italic-11/sheet.pbm` + `glyph_boxes.json`): Ornate italic script pixel alphabet (`149×89` source sheet) with all `62` verbatim glyphs (`a–z`, `A–Z`, `0–9`) plus all `18` composite Polish diacritics (`ą ć ę ł ń ó ś ź ż` and `Ą Ć Ę Ł Ń Ó Ś Ź Ż`; `6`-row x-height, `11`-row cap/ascender height, `5`-row descender depth, `7`-row digits).
- **`crossbar-lower-11`** (`tools/fonts/crossbar-lower-11/sheet.pbm` + `glyph_boxes.json`): Decorative lowercase pixel alphabet (`80×57` source sheet) with all `26` verbatim glyphs (`a–z`) plus all `9` composite lowercase Polish diacritics (`ą ć ę ł ń ó ś ź ż`, with automatic uppercase fallback), featuring 3-pixel horizontal stroke crossbars (`7`-row x-height, `11`-row ascender height / `12`-row looped `l`, `6`-row max descender depth).
- **`priscilla-script-lower-7`** (`tools/fonts/priscilla-script-lower-7/`): *Priscilla Juniors' Cross Stitch Book* (p. 30) Small Script Alphabet (`a–z`, `.`, plus `9` lowercase Polish diacritics; `4`-row x-height, `7`-row ascender height, `4`-row descender depth).
- **`priscilla-block-lower-7`** (`tools/fonts/priscilla-block-lower-7/`): *Priscilla Juniors' Cross Stitch Book* (p. 30) Small Block Alphabet (`a–z`, `.`, plus `9` lowercase Polish diacritics; `5`-row x-height, `7`-row ascender height, `3`-row descender depth).
- **`priscilla-simple-caps-7`** (`tools/fonts/priscilla-simple-caps-7/`): *Priscilla Juniors' Cross Stitch Book* (p. 31) A Simple Alphabet (`A–Z`, `.`, plus `9` uppercase Polish diacritics; delicate `7`-row eyelet-serif capitals, automatic lowercase fallback).
- **`priscilla-block-caps-8`** (`tools/fonts/priscilla-block-caps-8/`): *Priscilla Juniors' Cross Stitch Book* (p. 31) Capital Block Alphabet (`A–Z`, `.`, plus `9` uppercase Polish diacritics; bold `8`-row slab-serif capitals, automatic lowercase fallback).
- **`priscilla-eleven-mesh-11`** (`tools/fonts/priscilla-eleven-mesh-11/`): *Priscilla Juniors' Cross Stitch Book* (p. 32) Eleven-Mesh Alphabet (`A–Z` merged from `A–N` + `O–Z` "Suitable for Towels", plus `9` uppercase Polish diacritics; ornate `11`-row notched-serif capitals, automatic lowercase fallback).
- **`brooks-numerals-6`** (`tools/fonts/brooks-numerals-6/`): *Patterns for Cross Stitch* (Jenny Brooks Co., 1910, Plate 1) Cross-Stitch Numerals (`0–9`; `6`-row digit height).
- **`brooks-floral-caps-10`** (`tools/fonts/brooks-floral-caps-10/`): *Patterns for Cross Stitch* (Jenny Brooks Co., 1910, Plate 4) Floral Cross-Stitch Capitals (`A–Z`; `10`-row cap height with centered rosette flourishes).
- **`dmc-couture-caps-7`** (`tools/fonts/dmc-couture-caps-7/`): *L'ABC de la Couture* (DMC, p. 15) Eyelet-Serif Capitals & Numerals (`A–Z`, `0–9`, plus `9` uppercase Polish diacritics; `7`-row cap/digit height).
- **`dillmont-script-caps-26`** (`tools/fonts/dillmont-script-caps-26/`): *Alphabete für die Stickerin* (Th. de Dillmont, ca. 1900, Tafeln 2–3) Calligraphic Script Capitals (`A–Z`, `&`; `26`-row cap height).
- **`dillmont-baroque-caps-28`** (`tools/fonts/dillmont-baroque-caps-28/`): *Alphabete für die Stickerin* (Th. de Dillmont, ca. 1900, Tafeln 4–5) Baroque Scrolled Capitals (`A–Z`; `28`-row cap height, `3`-row descender on `Q`).
- **`dillmont-rococo-caps-35`** (`tools/fonts/dillmont-rococo-caps-35/`): *Alphabete für die Stickerin* (Th. de Dillmont, ca. 1900, Tafeln 6–8) Rococo Leaf-Medallion Capitals (`A–Z` with `J` aliased to `I` and matching composite `Y`; `35`-row cap height).

Run `python3 tools/bitmap_alphabet_chart.py list-fonts` to list all saved presets and their available characters.

## Workflow

### 1. Confirm Inputs

1. **Alphabet source**:
   - **Built-in font preset**: If the user asks to use a saved font (e.g., `script-italic-11`, `crossbar-lower-11`, `priscilla-script-lower-7`, `priscilla-block-lower-7`, `priscilla-simple-caps-7`, `priscilla-block-caps-8`, `priscilla-eleven-mesh-11`, or "the saved font") or doesn't attach a custom alphabet sheet, run `list-fonts` and use `--font <name>`.
   - **User-provided alphabet bitmap**: Locate the user's 1-bit monochrome alphabet PNG/BMP/PBM (e.g., `/home/antigravity/upload/<filename>` or a workspace path).
   - If the user provided a **camera photo or scanned book page** instead of a clean 1-bit bitmap, digitize it first with the `punchcard-chart-scanner` skill (or use `bitmap-font-digitizer` to turn scanned vintage alphabet plates into a reusable built-in preset).
2. **Target text**: Confirm the exact word, phrase, or multi-line text to typeset (and any capitalization, diacritics, spacing, width, padding, or inversion preferences).

### 2. Inspect & Visually Verify Custom Alphabet Sheets

*(Skip to Step 3 when using a pre-verified built-in preset such as `--font crossbar-lower-11` or `--font script-italic-11`.)*

Always inspect a new user-provided source image **both visually and programmatically** before composing:

1. Call `view_file` on the source alphabet image to verify the exact character order (e.g., `a–z`, `A–Z`, digits, punctuation) and check for stray pixels or touching glyphs.
2. Run `inspect`:
   ```bash
   python3 tools/bitmap_alphabet_chart.py inspect \
     --image "<alphabet_png>" \
     --ascii
   ```
3. Check the JSON output:
   - Verify the number of detected `bands` and `glyph_count` per band matches the visual character rows.
   - Verify `estimated_baseline` for each band (auto-computed as the modal bottom `y` of non-descender glyphs).
   - If the sheet is **not** standard 26-letter `a–z` or 36-char `a–z0–9` (for example, uppercase + punctuation, custom order, or partial alphabet), prepare `--rows "row1chars,row2chars,..."`.
   - If a band contains mostly descenders or auto-baseline is off, prepare `--baselines "y1,y2,..."`.
   - If two glyphs touch horizontally or a single glyph splits into two column spans (e.g., `"` or italic overhangs), write a JSON map (`{"char": {"x0": ..., "y0": ..., "x1": ..., "y1": ..., "baseline": ...}}`) — optionally including `_composites` for diacritics — and pass `--glyph-boxes`.

### 3. Compose the Verified Binary Map & Charts

Run `compose` using either `--font <preset>` or `--image <path>`:

```bash
# Using a saved built-in font preset:
python3 tools/bitmap_alphabet_chart.py compose \
  --font script-italic-11 \
  --text "<word or line1\nline2>" \
  --out-dir "<output_dir>" \
  --ascii

# Or using a custom user-provided alphabet bitmap:
python3 tools/bitmap_alphabet_chart.py compose \
  --image "<alphabet_png>" \
  --text "<word or line1\nline2>" \
  --out-dir "<output_dir>" \
  --ascii
```

Key options:
- `list-fonts` — Lists all built-in saved font presets, available characters, composites, and metrics.
- `--font <name>` — Loads the bundled 1-bit sheet and verified `glyph_boxes.json` for a saved preset (e.g., `--font script-italic-11`).
- `--rows "abcdefghi,jklmnopqr,stuvwxyz"` — Explicit per-band character labels (auto-inferred when total glyphs = 26 or 36).
- `--baselines "11,32,50"` — Explicit baseline `y` per row band.
- `--glyph-boxes <path.json>` — Explicit per-character bounding boxes and optional `_composites` diacritic definitions.
- `--gap 1` — Default inter-letter gap in stitches (`1` is cohesive for knitted/pixel words; use `--gap 2 --no-kern` for wide specimen-sheet spacing).
- **Safe optical kerning** (enabled by default; disable with `--no-kern`): Tightens bounding-box gaps down to `0` only when foreground pixels keep ≥ `gap` empty cells on every shared row **and** never touch 8-connectedly (no diagonal kissing). Override individual pairs with `--kern "fr:0,To:-1"`.
- `--space-width N`, `--line-gap N`, `--align left|center|right` — Multi-word and multi-line layout.
- `--pad-x N`, `--pad-y N`, `--canvas-width W` — Add border margins or center the text inside an exact needle count (e.g., `--canvas-width 80`).
- `--invert-source` / `--invert-output` — Handle light-on-dark source sheets or inverted knitting polarity.
- `--gauge-aspect 1.35` — Knitted stitch width/height aspect ratio for the gauge preview PNG and SVG (standard 4.5 mm Brother gauge ≈ `1.35`).

The script automatically asserts **100% bit-exact pixel equality** (`verified_bit_exact: true`) for every placed glyph (and composite diacritic overlay) against the source bitmap and verifies zero overlaps and zero stray pixels.

### 4. Visually Inspect & Deliver

1. Visually inspect the generated `<stem>_<W>x<H>_chart.png` and `<stem>_<W>x<H>_gauge_chart.png` with `view_file` to verify spacing, baseline alignment, and readability at knitted gauge proportion.
   - If any pair looks too tight or too wide, re-run with `--kern` or `--gap` / `--no-kern` and re-verify.
2. Check the reported `stats` for Brother KH-930 / KR-850 readiness:
   - **Width**: verify `kh930_200_needle_ok` (`≤ 200` needles) and note centered needle placement (e.g., `82` sts centers on `L41–R41`).
   - **Mirroring**: always provide both `<stem>_<W>x<H>_1bit.png` (readable) and `<stem>_<W>x<H>_1bit_mirrored.png` (for KH-930 upload workflows that mirror text horizontally).
   - **Floats**: if `long_float_count > 0` (`> 5` stitches), recommend **KR-850 2-color DBJ with native KH-930 KRC** (`P-H = H`, `Rack = 5`, even ribber needles with `lili` buttons, main carriage `KC` + both `PART` buttons), **intarsia**, **duplicate stitch**, or **Fair Isle with float catching**.
3. Present the chart clearly:
   - Copy the numbered chart PNG(s) into the artifact directory and create a concise markdown artifact embedding the 1:1 stitch chart + knitted gauge preview, exact bottom-up ASCII binary map, glyph placement table, and clickable `file://` links to the 1-bit PNGs and SVG.
   - For downstream Brother KH-930 tiling, inversion, or multi-color KR-850 DBJ pre-separation, hand off `<stem>_<W>x<H>_1bit.png` to `tools/kh930_chart_prep.py` (see the `kh930-chart-prep` skill).
