---
name: km-book-index
description: Builds and queries a lightweight Markdown Table of Contents index (KM_BOOKS_INDEX.md) for scanned Brother KH-930, KR-850, Stitch World, and machine-knitting reference PDFs in Google Drive using parallel OCR. Use before downloading large scanned PDFs from a Google Drive library folder.
---

# Machine Knitting Reference Books Index & Lookup Workflow

Scanned vintage Brother manuals and Stitch World pattern books are typically **image-only PDFs** with no local text layer. Maintain a lightweight Markdown index (`KM_BOOKS_INDEX.md`) in your Google Drive reference folder so sessions can jump straight to exact PDF page numbers without re-OCR'ing hundreds of megabytes.

## Configuration

Set your private Drive IDs in your local environment or project-scoped setup script (never commit personal IDs to a public repo):
- `KM_DRIVE_FOLDER_ID` — Google Drive folder containing your scanned knitting PDFs
- `KM_BOOKS_INDEX_ID` — Google Drive file ID of your cached `KM_BOOKS_INDEX.md`

## Fast Lookup Workflow

1. **Fetch your cached index first** (instant):
   ```bash
   gdrive readonly download "${KM_BOOKS_INDEX_ID}" --out /tmp/KM_BOOKS_INDEX.md
   ```
2. **Optional Drive-side full-text search** (uses Google Drive's server-side OCR across all PDFs):
   ```bash
   gdrive readonly search --parent-id "${KM_DRIVE_FOLDER_ID}" --content-contains "<keyword>"
   ```
3. **Download only the target book**, then jump straight to the PDF page range from `KM_BOOKS_INDEX.md`:
   ```bash
   gdrive readonly download <FILE_ID> --out /tmp/book.pdf
   # Render target pages to PNG for visual inspection:
   pdftoppm -png -r 150 -f <start> -l <end> /tmp/book.pdf /tmp/page
   # Or OCR specific pages in parallel:
   python3 tools/km_book_index.py --pdf /tmp/book.pdf --pages <start>-<end> --dpi 140 --workers 2
   ```

## Building or Updating `KM_BOOKS_INDEX.md`

1. List PDFs in your Drive folder (`gdrive readonly ls "${KM_DRIVE_FOLDER_ID}" --json`).
2. Download new PDFs to `/tmp/` and scan their TOC/front-matter pages (or back-matter pages, as some Stitch World supplements place the TOC at the end):
   ```bash
   python3 tools/km_book_index.py --pdf /tmp/<new_book>.pdf --pages 1-8 --dpi 130 --workers 2
   ```
3. Update `/tmp/KM_BOOKS_INDEX.md` with page counts, approximate `PDF - Book` page offsets, and section listings, then upload or update in place:
   ```bash
   gdrive mutate update "${KM_BOOKS_INDEX_ID}" /tmp/KM_BOOKS_INDEX.md
   ```
