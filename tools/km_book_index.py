#!/usr/bin/env python3
"""Scan Brother / machine-knitting PDFs and extract page counts + OCR'd TOC/section pages.

Usage:
  python3 km_book_index.py --dir /tmp/km_books --pages 1-8 --out /tmp/toc_scan.txt
  python3 km_book_index.py --pdf /tmp/book.pdf --pages 1-6 --dpi 140 --workers 4
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import io
from pathlib import Path
from typing import List, Tuple

import pymupdf
import pytesseract
from PIL import Image


def parse_pages(spec: str, total: int) -> List[int]:
    """Parse 1-based page range spec like '1-6,10,12-14' into 0-based page indices."""
    out: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = max(1, int(a_s)), min(total, int(b_s))
            out.extend(range(a - 1, b))
        else:
            p = int(part)
            if 1 <= p <= total:
                out.append(p - 1)
    return sorted(set(out))


def _ocr_single_page(task: Tuple[str, int, int]) -> Tuple[int, str]:
    pdf_path, page_idx, dpi = task
    doc = pymupdf.open(pdf_path)
    try:
        txt = doc[page_idx].get_text().strip()
        if not txt:
            pix = doc[page_idx].get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            txt = pytesseract.image_to_string(img).strip()
        cleaned = "\n".join(line.strip() for line in txt.splitlines() if line.strip())
        return page_idx, cleaned
    finally:
        doc.close()


def scan_pdf(path: Path, page_spec: str, dpi: int, workers: int) -> str:
    doc = pymupdf.open(str(path))
    total = len(doc)
    doc.close()
    indices = parse_pages(page_spec, total)
    tasks = [(str(path), idx, dpi) for idx in indices]

    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(_ocr_single_page, tasks))
    else:
        results = [_ocr_single_page(t) for t in tasks]

    lines = [f"## {path.name} ({total} pages)\n"]
    for idx, cleaned in results:
        lines.append(f"### Page {idx + 1}\n{cleaned or '(no text detected)'}\n")
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description="Extract page counts and OCR text from scanned knitting PDFs")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--pdf", help="Single PDF file to scan")
    group.add_argument("--dir", help="Directory of PDF files to scan")
    p.add_argument("--pages", default="1-6", help="1-based page spec, e.g. '1-6,10' (default: 1-6)")
    p.add_argument("--dpi", type=int, default=140, help="OCR render DPI (default: 140)")
    p.add_argument("--workers", type=int, default=4, help="Parallel worker processes (default: 4)")
    p.add_argument("--out", help="Optional output file path")
    args = p.parse_args()

    chunks: List[str] = []
    if args.pdf:
        chunks.append(scan_pdf(Path(args.pdf), args.pages, args.dpi, args.workers))
    else:
        for pdf_path in sorted(Path(args.dir).glob("*.pdf")):
            chunks.append(scan_pdf(pdf_path, args.pages, args.dpi, args.workers))

    result = "\n---\n\n".join(chunks)
    if args.out:
        Path(args.out).write_text(result, encoding="utf-8")
        print(f"Wrote {args.out} ({len(result)} chars)", flush=True)
    else:
        print(result, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
