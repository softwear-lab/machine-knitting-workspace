---
name: drive-chart-triage
description: >-
  Visually classifies extracted pattern/chart PNGs in a Google Drive folder (for
  example, separating charts that contain stitched letters, numbers, monograms, or
  text mottos from pure pictorial/geometric patterns, or sorting by color/technique)
  and moves them into newly created Drive subfolders with resumable checkpointing
  and exact live count verification. Use whenever the user asks to sort, categorize,
  or move extracted chart images into Google Drive subfolders based on visual content.
---

# Google Drive Chart Visual Triage & Folder Sorter

Reliably classifies large sets of chart PNGs (hundreds to thousands of files) by
**actual visual content** and moves them into Google Drive subfolders without misses,
duplicates, or rate-limit failures.

## Bundled Scripts

- [`scripts/move_drive_files.py`](./scripts/move_drive_files.py): Resumable parallel Google Drive mover (`gdrive mutate mv`) with `moved.json` checkpointing, exponential-backoff retries, and manifest integrity assertions.

## Step 1: Snapshot Live Drive Contents & Create Target Subfolders

1. Snapshot the live source folder directly from Google Drive (authoritative `{name, id}` list):
   ```bash
   gdrive readonly ls "<FOLDER_ID>" --json > "<scratch>/drive_items.json"
   ```
2. Create the target subfolders inside `<FOLDER_ID>` (for example, `"Letters, Numbers & Characters"`
   and `"Patterns & Motifs"`):
   ```bash
   gdrive mutate mkdir "<FOLDER_A_NAME>" --parent "<FOLDER_ID>" --json
   gdrive mutate mkdir "<FOLDER_B_NAME>" --parent "<FOLDER_ID>" --json
   ```

## Step 2: 100% Visual Classification (Never Filenames Alone)

Filenames frequently omit embedded monograms, initials, dates, or mottos (e.g., `no30.png`
containing a stitched `K`, `altar_lace.png` containing `IHS`, `t75_anchor.png` containing
`O O` / `B B`), while non-pattern margin counting numbers (`10, 20, 30...`), assembly
markers, or stray printed captions (`Fig. 12`) must **not** trigger character classification.

1. Locate existing `verify_sheet_*.png` contact sheets on disk (or generate labeled
   contact sheets with `pdf-pattern-book-extractor/scripts/make_verify_sheets.py`; if
   files exist only in Drive, download them to scratch first).
2. Partition contact sheets across **3–4 parallel `research` subagents** (~15–18 sheets
   each). Instruct each reviewer to:
   - Cross-check every thumbnail against the exact Drive filenames in `drive_items.json`.
   - Classify strictly by the **stitched/charted pattern design inside the grid**
     (ignoring outer 10-stitch margin ruler ticks, assembly letters, and printed captions).
   - Open full-resolution PNGs with `view_file` for any small or ambiguous motif.
   - Return strict JSON `{filename: short_visual_reason}` plus exact checked counts
     confirming 100% coverage (`sum(checked) == total Drive PNGs`).

## Step 3: Resumable Parallel Move & Exact Count Verification

1. Write `<scratch>/move_plan.json` mapping `{filename: target_folder_id}` for every
   non-folder file in `<scratch>/drive_items.json`.
2. Run the resumable parallel mover:
   ```bash
   python3 <skill_dir>/scripts/move_drive_files.py \
     --drive-items "<scratch>/drive_items.json" \
     --plan "<scratch>/move_plan.json" \
     --checkpoint "<scratch>/moved.json" \
     --workers 6
   ```
3. Verify live Drive folder counts directly after completion:
   ```bash
   gdrive readonly ls "<FOLDER_ID>" --json
   gdrive readonly count "<FOLDER_A_ID>"
   gdrive readonly count "<FOLDER_B_ID>"
   ```
   Confirm the root folder contains **only** the newly created subfolders (`0` stray
   PNGs) and the sum of subfolder counts exactly equals the original file total.
