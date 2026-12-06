# Machine Knitting Workspace (Brother KH-930 + KR-850)

A workbench of CLI tools, AI agent skills, and cloud environment setup for machine knitting with a **Brother KH-930** main bed and **Brother KR-850** ribber.

- **Original electronics first**: Workflows prioritize native KH-930 console features (555 Stitch World I ROM patterns, user memory `901`–`998`, variation keys, `KRC` mode, and `img2track` / BrotherLink / PDD1 floppy emulation).
- **AYAB as optional fallback**: Supported when specifically needed for patterns exceeding KH-930 track memory or live row-by-row computer control.

## Repository Contents

### CLI Tools (`tools/`)
- `tools/punchcard_chart_scanner.py` — Headless CLI wrapper for [softwear-lab/punchcard-scanner](https://github.com/softwear-lab/punchcard-scanner) that scans photos of punchcards, cross-stitch charts, or crochet filet patterns into exact 1-to-1 pixel binary PNGs (auto-detecting corners, rows/columns, and optimal sliders by default, with optional `--auto-enhance` contrast normalization).
- `tools/bitmap_alphabet_chart.py` — Deterministically segment a 1-bit monochrome alphabet bitmap image (auto-detecting row bands, baselines, and glyphs) and typeset words or multi-line text into bit-exact 1-bit PNGs (readable + horizontally mirrored for KH-930), numbered Brother-style PNG/SVG stitch charts, knitted gauge previews, and float reports without generative AI.
- `tools/kh930_chart_prep.py` — Analyze image dimensions against KH-930's 200-needle bed, detect Fair Isle floats > 5 stitches, convert/dither (Atkinson or Floyd-Steinberg), mirror, tile, export 1-bit PNG/BMP + gauge-aspect preview PNG + Brother-style numbered SVG stitch charts, and generate 2–4 color Double-Bed Jacquard (DBJ) separations for the KR-850 (`krc`, `pairs`, `single`).
- `tools/garment_shaping.py` — Calculate swatch gauge & stitch aspect ratio, generate Brother row-by-row taper schedules (sleeves, waist/hip, raglan, V-neck), short-row sloped shoulder Holding (`H`) schedules, and curved armhole/neckline schedules.
- `tools/km_book_index.py` — Parallel OCR scanner (`pymupdf` + `tesseract`) for extracting page counts and Tables of Contents from scanned machine-knitting PDF manuals and Stitch World books.

### Agent Skills (`.agents/skills/`)
- `brother-kh930-kr850` — Hardware profile, original-electronics-first conventions, and reference library workflow.
- `punchcard-chart-scanner` — Scan physical punchcards, cross-stitch charts, or crochet filet patterns into 1-to-1 pixel binary PNGs using the Punchcard Scanner CV pipeline (auto-detect + auto-adjust sliders by default, optional Auto-Enhance Contrast).
- `bitmap-alphabet-chart` — Deterministically extract glyphs from a 1-bit monochrome alphabet bitmap and typeset words or multi-line text into verified 1-bit stitch charts, mirrored KH-930 bitmaps, numbered grids, and gauge previews.
- `kh930-chart-prep` — Pattern preparation, float validation, mirroring reminders, and KR-850 DBJ color-separation workflows.
- `garment-shaping-calc` — Gauge conversion and Brother Row Counter (`RC`) shaping workflows.
- `km-book-index` — Fast lookup workflow for scanned reference PDFs using a cached `KM_BOOKS_INDEX.md` index (bring your own Google Drive folder/file IDs).

### Built-in Bitmap Fonts (`tools/fonts/`)

Used with `tools/bitmap_alphabet_chart.py --font <name>` (run `python3 tools/bitmap_alphabet_chart.py list-fonts` to inspect all presets):

| Font Preset | Character Set | Polish Diacritics | Metrics (`x-height` / `ascender` / `descender`) |
| --- | --- | --- | --- |
| `crossbar-lower-11` | `a–z` (26 lowercase; auto-lowercases uppercase input) | `ą ć ę ł ń ó ś ź ż` (9) | `7` / `11` (`12` looped `l`) / `6` rows |
| `script-italic-11` | `a–z`, `A–Z`, `0–9` (62 glyphs) | `ą ć ę ł ń ó ś ź ż` & `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (18) | `6` / `11` / `5` rows (`7`-row digits) |

#### `crossbar-lower-11`
Decorative lowercase pixel alphabet with 3-pixel horizontal stroke crossbars, looped ascenders/descenders, and Polish diacritics:

![crossbar-lower-11 font specimen](tools/fonts/crossbar-lower-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font crossbar-lower-11 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `script-italic-11`
Ornate italic script alphabet with uppercase, lowercase, digits, and full uppercase/lowercase Polish diacritics:

![script-italic-11 font specimen](tools/fonts/script-italic-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font script-italic-11 --text "Zażółć gęślą jaźń 1984" --out-dir out/ --ascii
```

### Environment Setup (`.agents/environment.json`)
Automatically installs:
- **System tools**: `poppler-utils`, `tesseract-ocr`
- **Python packages** (`requirements.txt`): `pymupdf`, `pytesseract`, `pillow`, `numpy`, `matplotlib`, `opencv-python-headless`, `scikit-image`, `svgwrite`, `knit-script` (including `knit-graphs`, `virtual-knitting-machine`, `knitout-interpreter`), and `playwright` (with Chromium)
- **Reference & tool clones** (gitignored under `tools/`): `adafruit/knitting_machine`, `stg/knittington`, and [`softwear-lab/punchcard-scanner`](https://github.com/softwear-lab/punchcard-scanner)

## Quick Start

```bash
# Install system dependencies (Ubuntu/Debian)
sudo apt-get update && sudo apt-get install -y poppler-utils tesseract-ocr

# Install Python dependencies & Playwright Chromium
pip install -r requirements.txt
playwright install chromium

# Scan a punchcard, cross-stitch, or crochet filet photo into a 1-to-1 binary PNG
python3 tools/punchcard_chart_scanner.py --image chart.jpg --type filet

# List built-in bitmap font presets and typeset a word into KH-930 stitch charts
python3 tools/bitmap_alphabet_chart.py list-fonts
python3 tools/bitmap_alphabet_chart.py compose \
  --font crossbar-lower-11 --text "fragile" --out-dir out/ --ascii

# Or typeset from your own 1-bit monochrome alphabet bitmap image
python3 tools/bitmap_alphabet_chart.py compose \
  --image alphabet_1bit.png --text "fragile" --out-dir out/ --ascii

# Analyze a pattern image
python3 tools/kh930_chart_prep.py analyze motif.png

# Prepare a 1-bit KH-930 chart with gauge preview and SVG grid
python3 tools/kh930_chart_prep.py prep photo.jpg \
  -o kh930_pattern.png --width 120 --aspect-compensate 1.35 \
  --dither atkinson --mirror --preview preview.png --svg chart.svg

# Calculate sleeve taper schedule
python3 tools/garment_shaping.py taper \
  --sts-per-10cm 32 --rows-per-10cm 44 \
  --start-sts 64 --end-sts 112 --total-rows 160 --both-sides
```

## Connecting Your Own Reference Book Library

Personal Google Drive folder and file IDs are intentionally omitted from this public repository. To wire up your own scanned Brother manuals or Stitch World PDFs, set these environment variables in your private project setup or local shell (e.g., `~/.bashrc` or project-scoped `env-setup.sh`):

```bash
export KM_DRIVE_FOLDER_ID="<your-gdrive-folder-id>"
export KM_BOOKS_INDEX_ID="<your-KM_BOOKS_INDEX.md-file-id>"
```
