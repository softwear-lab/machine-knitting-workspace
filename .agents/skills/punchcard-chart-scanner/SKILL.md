---
name: punchcard-chart-scanner
description: Scan photos or scans of knitting punchcards, cross-stitch charts, or crochet filet patterns into exact 1-to-1 pixel binary PNGs using the Punchcard Scanner computer-vision pipeline. Automatically detects corners, grid columns/rows, and optimal sliders, with optional Auto-Enhance Contrast offered after the initial output. Use whenever the user wants to scan, digitize, or convert a punchcard, cross-stitch, or filet crochet image into a 1-bit chart PNG.
---

# Punchcard Chart Scanner

Use `tools/punchcard_chart_scanner.py` (also on `PATH` as `punchcard_chart_scanner.py`) to digitize photos or scans of physical knitting punchcards, cross-stitch charts, or crochet filet patterns into exact **1-to-1 pixel 1-bit PNGs** (1 pixel per stitch/cell) via the [softwear-lab/punchcard-scanner](https://github.com/softwear-lab/punchcard-scanner) computer-vision pipeline.

## Workflow

### 1. Gather Required Parameters (Image + Pattern Type)

1. **Image**: Locate the image file provided or uploaded by the user (e.g., `/home/antigravity/upload/<filename>` or a workspace path). If no image was provided yet, ask the user to attach or specify the image path.
2. **Pattern Type**: Must be one of the 3 supported types:
   - `punchcard` — Punchcard (punched holes in a grid)
   - `cross_stitch` — Cross Stitch (X / symbol marks inside grid squares)
   - `filet` — Crochet Filet (solid filled squares vs. open mesh, gridded or gridless)
   - If the user did not specify the pattern type (or if it is ambiguous), ask them using `ask_question` with these 3 options before scanning.

### 2. Run the Default Scan (Auto-Detect + Auto-Adjust Sliders, Auto-Enhance OFF)

By default, always run **with**:
- Auto-Detect corners & grid dimensions (`cols × rows`) — **ON**
- Auto-Adjust Sliders (`Threshold`, `Sampling Width` / `Mark Sensitivity` / `Fill Coverage`, `Border Inset Margin`) — **ON**
- Auto-Enhance Contrast — **OFF** (optional, offered in Step 3)

```bash
python3 tools/punchcard_chart_scanner.py \
  --image "<input_image_path>" \
  --type "<punchcard|cross_stitch|filet>" \
  --out "<output_dir>/<stem>_scanned.png" \
  --preview "<output_dir>/<stem>_preview.png"
```

The script automatically locates `softwear-lab/punchcard-scanner` (checking the mounted repo, `tools/punchcard-scanner`, or auto-cloning it if missing) and prints JSON to stdout containing `cols`, `rows`, `auto_detect_toast`, `auto_tune_toast`, `sliders`, `output_png`, and `preview_png`.

### 3. Inspect Output & Offer Optional Auto-Enhance Contrast

1. Visually inspect `preview_png` with `view_file` to verify corner alignment and fine detail preservation.
2. Report to the user:
   - Detected grid size (`cols × rows`) and pattern type
   - Auto-adjusted slider settings (`sliders`)
   - Clickable `file://` links to the **1-to-1 binary PNG** (`output_png`) and **side-by-side preview** (`preview_png`)
3. **Ask the user** whether they want to keep this scan or re-scan with:
   - **Auto-Enhance Contrast** (`--auto-enhance`) — helpful for dim, hazy, or unevenly shadowed photos
   - **Invert Polarity** (`--invert`) — for light marks on a dark background
   - **Manual overrides** — custom `--cols`, `--rows`, `--threshold`, `--radius`, `--sensitivity`, `--coverage`, or `--margin`

### 4. Optional Re-Scan or Handoff to `kh930-chart-prep`

- If the user requests Auto-Enhance Contrast, re-run with `--auto-enhance` and compare visually:
  ```bash
  python3 tools/punchcard_chart_scanner.py \
    --image "<input_image_path>" \
    --type "<punchcard|cross_stitch|filet>" \
    --auto-enhance \
    --out "<output_dir>/<stem>_enhanced.png" \
    --preview "<output_dir>/<stem>_enhanced_preview.png"
  ```
- Once finalized, the exported 1-to-1 binary PNG can be passed directly to `tools/kh930_chart_prep.py analyze <output_png>` (see the `kh930-chart-prep` skill) for Brother KH-930 200-needle validation, Fair Isle float checks, horizontal mirroring, or KR-850 DBJ separation.
