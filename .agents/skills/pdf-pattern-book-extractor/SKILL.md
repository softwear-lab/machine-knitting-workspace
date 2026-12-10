---
name: pdf-pattern-book-extractor
description: >-
  Audits a Google Drive folder of scanned knitting, cross-stitch, filet crochet,
  or embroidery PDF books for public-domain/license status and duplicate editions,
  asks for user confirmation, then extracts individual punchcard-chart-scanner-ready
  RGB PNG charts (one chart per image) with mandatory contact-sheet visual QA and
  resumable Google Drive upload. Use whenever the user asks to process a folder of
  pattern-book PDFs into individual cropped chart images.
---

# PDF Pattern-Book Chart Extractor

End-to-end workflow for turning a Google Drive folder of scanned pattern-book PDFs
into clean, visually verified, single-chart PNGs ready for `punchcard-chart-scanner`.

## Bundled Scripts

- [`scripts/make_verify_sheets.py`](./scripts/make_verify_sheets.py): Generates labeled 4×5 RGB contact sheets (`verify_sheet_01.png`, ...) covering 100% of PNGs in a `charts/` folder for mandatory visual QA.
- [`scripts/upload_charts.py`](./scripts/upload_charts.py): Resumable, rate-limit-safe Google Drive uploader (`gdrive mutate upload`) with per-file `uploaded.json` checkpointing, pacing, and exponential-backoff retries.

## Phase 0: Pre-Flight Check

1. Verify `gdrive` authentication (`gdrive auth status`) and list all PDFs in the
   user-provided source folder (`gdrive readonly ls <SOURCE_FOLDER_ID> --json`).
2. Confirm destination folder exists (`gdrive readonly info <DEST_FOLDER_ID> --json`).
3. Create an isolated scratch directory per book under
   `<artifact_dir>/scratch/books/<slug>/` (ASCII lowercase slug per PDF). Keep
   downloaded PDFs on disk across phases so Phase 2 does not re-download them.

## Phase 1: Copyright, License, Reprint & Duplicate Audit (Mandatory Gate)

Do **not** crop or upload any charts before completing Phase 1 and receiving explicit
user approval.

For every PDF (use `/swarm` in waves of **6–8 workers** when the user invokes
`/swarm`, otherwise parallel `research` subagents or batches):
1. Download the PDF once to `<work_dir>/<slug>.pdf` (`gdrive readonly download`).
2. Inspect `doc.metadata`, page count, and embedded text via `pymupdf`.
3. Render the first ~8 pages and last ~3 pages (~130 DPI) plus 1–2 low-res overview
   contact sheets of the interior, and inspect them visually with `view_file`.
4. Check explicitly for:
   - **Original publication year & country** (verify ambiguous or undated books via web search; watch for printer date codes such as DMC `MMYY`).
   - **Modern facsimile reprints & misdated catalog entries** (e.g., 1970s–1990s reprints of pre-1931 books, or catalog date errors): separate underlying pre-1931 public-domain plates from modern added covers, gauge notes, or wrapper pages.
   - **Digitizer license notices** (CC0, Internet Archive, Smithsonian, Library of Congress, Antique Pattern Library non-commercial terms, watermarks).
   - **Duplicate editions & omnibus overlaps** across the folder (e.g., 1911 vs. 1915 printings of the same book, or a compilation reprinting another PDF in the folder).
   - **Chart suitability preview** (monochrome vs. multicolor plates, approximate chart page count & chart count, non-grid sections to skip).
5. Present a concise grouped table (**Clean Public Domain**, **PD Inside Modern Reprints**,
   **Unclear / Copyrighted**, **Duplicates**) and use `ask_question` to confirm:
   - Which books to proceed with (and whether to deduplicate overlapping editions)
   - Upload layout (flat with book-name filename prefixes vs. one subfolder per book)
   - Whether to include multicolor / multi-symbol plates alongside monochrome grids

## Phase 2: Per-Chart Extraction & Mandatory Visual QA

Run heavy extraction in **quota-safe waves of 4–6 workers** (avoid launching 15+
vision workers simultaneously). Kill finished workers cleanly between waves. Always
check existing `<work_dir>/charts/`, `<work_dir>/verify_sheet_*.png`, and
`<work_dir>/uploaded.json` first so resumed workers skip already-completed work.

### Cropping Standards (`punchcard-chart-scanner` Ready)
- **Format & resolution**: Full-color RGB PNG (**never pre-binarize** — let
  `punchcard-chart-scanner` handle thresholding and unwarping). Render at
  `250–300 DPI` (or `~2000–2800 px` max dimension for high-res phone-photo PDFs).
- **Naming**: Strict ASCII lowercase, zero-padded, ≤ 60 chars:
  `<slug>__p<PPP>__c<CC>_<short_tag>.png`
- **One chart = one image**:
  - Segment multi-chart pages into individual motifs, borders, corners, or strips.
  - Keep a continuous alphabet/numeral table intact as **1 chart** per alphabet style
    (do not split `A–Z` into 26 single-letter PNGs).
  - Rotate sideways (`90°`/`270°`) charts upright (`0°`).
  - Split 2-page gutter spreads into clean `_left`/`_right` (or `_top`/`_bottom`)
    halves with a small (~10 px) seam overlap so zero stitches are lost at the spine.
  - Leave `~20–25 px` of clean paper margin around all 4 outer corners for reliable
    corner detection.
  - For tightly nested charts (L-corners, diagonal triangles, interleaved medallions),
    isolate with connected-component or polygon masks filled using **sampled local
    paper tone** (or plate ink on inverted/dark plates) so zero neighbor stitches,
    divider bars, or captions (`Fig. XX`) leak into the crop.
- **Exclusions**: Skip finished-item photographs, prose text, non-grid whitework/tracing
  templates (`Bausen`), stitch-construction diagrams, ads, and modern reprint wrapper
  or note pages.

### Mandatory Visual QA Gate (Before Any Upload)
1. Build labeled verification contact sheets covering **100%** of `charts/*.png`:
   ```bash
   python3 <skill_dir>/scripts/make_verify_sheets.py \
     --charts-dir "<work_dir>/charts" \
     --out-dir "<work_dir>"
   ```
2. Visually inspect **every** `verify_sheet_*.png` with `view_file` (plus full-res
   spot checks on tightly masked seams or overlapping motifs).
3. Fix every defect (clipped stitch, neighbor leak, caption fragment, sideways chart,
   wrongly included photo/text) and rebuild + re-verify affected sheets before uploading.

## Phase 3: Resumable Google Drive Upload & Verification

1. Upload all verified PNGs using the checkpointed uploader:
   ```bash
   python3 <skill_dir>/scripts/upload_charts.py \
     --charts-dir "<work_dir>/charts" \
     --parent-id "<DEST_FOLDER_ID>" \
     --manifest "<work_dir>/uploaded.json"
   ```
   (If uploading per-book subfolders, create the book's subfolder first with
   `gdrive mutate mkdir` and pass its ID as `--parent-id`.)
2. Verify `len(uploaded.json) == len(charts/*.png)` and `0` upload failures.
3. After all waves complete, verify the live Google Drive destination count matches
   the exact sum of all book manifests:
   ```bash
   gdrive readonly count "<DEST_FOLDER_ID>"
   ```
