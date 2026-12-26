---
name: kh930-chart-prep
description: Prepares, validates, dithers, mirrors, tiles, and color-separates pattern images and Stitch World scans for the Brother KH-930 (original electronics) and KR-850 ribber. Use when turning images, sketches, or Stitch World charts into KH-930-ready 1-bit PNG/BMP bitmaps, checking Fair Isle floats, exporting SVG stitch charts, or preparing 2-4 color Double-Bed Jacquard (DBJ) separations.
---

# Brother KH-930 + KR-850 Pattern Chart Preparation

Use `tools/kh930_chart_prep.py` (also on `PATH` as `kh930_chart_prep.py`) together with `Pillow`, `numpy`, `opencv-python-headless`, `scikit-image`, and `svgwrite` to prepare clean, machine-ready stitch charts.

## Original-Electronics Constraints (KH-930 + KR-850)

- **Maximum needle width**: **200 needles** (L100–R100, 4.5 mm standard gauge).
- **Custom memory slots**: Patterns `901`–`998` (stored in KH-930 RAM; backed up/loaded via `552` / `551` using `img2track`, BrotherLink + DesignaKnit, or PDD1 floppy emulation).
- **Horizontal mirroring**: Brother KH-930 mirrors custom patterns horizontally depending on upload software and side of work—always confirm orientation for text, logos, or asymmetric lace/DBJ before transferring.
- **Fair Isle float length**: Keep single-bed floats at **≤ 5 stitches** (or plan float catching / switch to KR-850 Double-Bed Jacquard).
- **Stitch aspect ratio**: Standard-gauge stitches are typically ~1.3–1.4× wider than they are tall; always preview with gauge aspect correction (`--preview`) or compensate height (`--aspect-compensate`) when converting photos.
- **KR-850 Double-Bed Jacquard (DBJ)**:
  - **2-color DBJ (native KRC)**: Export an unseparated 1-bit bitmap (`--mode krc`) and engage the KH-930 **KRC** key on the console.
  - **2–4 color DBJ (pre-separated)**: Use `--mode pairs` (Method A: 2 passes per color per design row, KRC OFF) or `--mode single` (Method C: 1 row per color, engage Double Length key on KH-930 if changing colors every 2 rows).
  - On the **KR-850**: P-H lever = `H`, Rack = `5`, even number of ribber needles for `lili` birdseye backing, main carriage `KC` + both `PART` buttons.

## CLI Workflow (`tools/kh930_chart_prep.py`)

### 1. Analyze an image or Stitch World crop
```bash
python3 tools/kh930_chart_prep.py analyze input.png
```
Checks stitch/row dimensions, 200-needle limit, color count, estimated raw 1-bit byte size, and flags any Fair Isle float runs > 5 stitches (numbered bottom-up by knit row).

### 2. Prepare a 1-bit KH-930 bitmap + gauge preview + SVG stitch chart
```bash
python3 tools/kh930_chart_prep.py prep photo.jpg \
  -o kh930_pattern.png \
  --width 120 \
  --aspect-compensate 1.35 \
  --dither atkinson \
  --mirror \
  --preview preview_gauge.png \
  --svg chart_grid.svg
```
- `--dither`: `none` (clean charts/pixel art), `atkinson` (crisp high-contrast knitting dither), or `floyd` (Floyd-Steinberg).
- `--tile-x N --tile-y M`: tile a repeat to inspect alignment and seam intersections across the bed.
- `--invert`: swap selected (black) and unselected (white) needles.

### 3. Color-separate for KR-850 Double-Bed Jacquard
```bash
python3 tools/kh930_chart_prep.py dbj-sep design.png \
  -o dbj_sep.png \
  --colors 3 \
  --mode pairs \
  --mirror
```

## Uploading Prepared Charts to the KH-930 (`kh930-pdd-upload` Skill)

Once your 1-bit PNG/BMP chart (or DBJ separation) is ready, use the **`kh930-pdd-upload`** skill (`tools/kh930_pdd_upload.py`) to pack it into 2,048-byte KH-930 track `.dat` files (with automatic multi-track splitting and optional L-Carriage Memo prompts) and upload it over an FTDI `TTL-232R-5V` serial cable via `551` floppy emulation — keeping 100% original KH-930 electronics without AYAB.

## Reference Format Docs (Offline KH-930 Track Inspection)

Cloned by `.agents/environment.json` into `tools/kh930-ref/`:
- `tools/kh930-ref/adafruit-knitting_machine` (`brother.py`, `dumppattern.py`, `insertpattern.py`, `PDDemulate.py`)
- `tools/kh930-ref/knittington` (`doc/diskimage_format.txt`, `doc/kh940_format.txt`, `doc/lace_format.rst`)

Note: Cloud environments do not attach directly to a local USB/FTDI serial cable—generate 1-bit PNG/BMP charts or `.dat` track files here (`kh930_pdd_upload.py pack`), and run the serial upload step (`kh930_pdd_upload.py upload` or `serve`) locally.
