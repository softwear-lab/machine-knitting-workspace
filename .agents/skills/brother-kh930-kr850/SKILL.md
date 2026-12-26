---
name: brother-kh930-kr850
description: Hardware profile, original-electronics preference, and reference book workflow for a Brother KH-930 main bed and KR-850 ribber knitting setup (with optional AYAB fallback). Use when answering machine knitting questions, searching Brother manuals or Stitch World books, designing or checking stitch charts, or planning single-bed and double-bed techniques.
---

# Brother KH-930 + KR-850 Machine Knitting Setup

## Hardware & Preferences

- **Main bed**: Brother **KH-930** (standard gauge 4.5 mm, 200 needles L100–R100, electronic needle selection, 555 built-in Stitch World I patterns in ROM, user memory slots 901–998, built-in variation keys: Reverse, Mirror Image, Double Width, Double Length, Upside Down, KHC, and KRC; FB-100/PDD1 commands `550` Format / `551` Load / `552` Save / `553` Delete).
- **Ribber**: Brother **KR-850** (standard gauge 4.5 mm double-bed ribber attachment with P/H half-pitch lever, racking handle, slide lever, PR/tuck cam levers, and `lili` buttons for birdseye-backing double-bed jacquard).
- **Electronics preference (IMPORTANT)**: **Prefer original KH-930 electronics** by default — use built-in console controls, Stitch World ROM patterns, KRC mode, and original-electronics computer transfer workflows (`img2track`, BrotherLink + DesignaKnit, or PDD1/FB-100 serial floppy emulation).
- **AYAB (optional fallback only)**: **AYAB** can be set up if specifically needed (e.g., for patterns exceeding KH-930 track memory or live row-by-row computer control), but do **not** default to AYAB when original KH-930 electronics can do the job.

## Reference Book Library (Bring Your Own Google Drive IDs)

When working with scanned Brother manuals, Stitch World pattern books, or machine-knitting course PDFs stored in Google Drive, configure your private folder and index file IDs via environment variables (e.g., in your private project setup or `~/.bashrc`):

- `KM_DRIVE_FOLDER_ID`: Google Drive folder ID containing your reference PDFs
- `KM_BOOKS_INDEX_ID`: Google Drive file ID of your cached `KM_BOOKS_INDEX.md`

Typical library books supported by this workflow:
- Brother KH-930 / KH-940 User Guide (console, variation keys, KRC, FB-100 `550`–`553`, troubleshooting)
- Brother Knitting Techniques & Brother Ribber Techniques (single-bed and KR-850 double-bed techniques)
- Stitch World Pattern Books I, II, III, and Extras
- Regine Faust, *Fashion Knit Course Outline for Hand Knitting Machines* (includes Singer ↔ Toyota ↔ Brother lever/needle translation chart)

## Companion Skills & Preinstalled Tooling

- **`km-book-index`**: Fast lookup into scanned reference PDFs via `KM_BOOKS_INDEX.md` and `tools/km_book_index.py`.
- **`kh930-chart-prep`**: Pattern analysis, dithering, mirroring, Fair Isle float checking, SVG grids, and KR-850 DBJ color separations via `tools/kh930_chart_prep.py`.
- **`kh930-pdd-upload`**: Python 3 PDD1 / FB-100 serial floppy emulation, KH-930 2 KB track packing, L-Carriage `.lace` compilation + Memo prompts, and emulator vs. AYAB trade-offs via `tools/kh930_pdd_upload.py`.
- **`kh930-stitch-library`**: Modular KH-930 + KR-850 stitch recipes with SVG swatches, technical bed diagrams, and 1-bit charts.
- **`garment-shaping-calc`**: Swatch gauge metrics and Brother row-by-row shaping schedules (tapers, short-row shoulders, curved armholes/necklines) via `tools/garment_shaping.py`.
- **Preinstalled libraries**:
  - PDF/OCR: `poppler-utils`, `tesseract-ocr`, `pymupdf`, `pytesseract`
  - Image/Chart/SVG: `Pillow`, `numpy`, `matplotlib`, `opencv-python-headless`, `scikit-image`, `svgwrite`
  - Computational knitting research: `knit-script`, `knit-graphs`, `virtual-knitting-machine`, `knitout-interpreter`
- **Original-electronics format references** (cloned by `.agents/environment.json` into `tools/kh930-ref/`): `adafruit-knitting_machine` and `knittington`.
