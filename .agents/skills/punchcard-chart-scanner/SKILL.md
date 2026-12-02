---
name: punchcard-chart-scanner
description: Scan photos or scans of knitting punchcards, cross-stitch charts, or crochet filet patterns into exact 1-to-1 pixel binary PNGs using the Punchcard Scanner computer-vision pipeline. Automatically detects corners, grid columns/rows, and optimal sliders, supports Coons-patch curved-edge unwarping for physical lace or curved book pages, output polarity flipping, and optional Auto-Enhance Contrast. Use whenever the user wants to scan, digitize, or convert a punchcard, cross-stitch, or filet crochet image into a 1-bit chart PNG.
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
3. **Curved Edges / Physical Cloth or Lace Check**:
   - Inspect the source image first with `view_file`.
   - If the photo shows **physical crochet filet lace, cloth, or a curved book/magazine page** with noticeably bowed/wavy outer edges (or light-on-dark thread lace), enable **`--unwarp-curved`** (Coons-patch curved-edge rectification) so the 4 curved boundaries are straightened into an exact rectangle before grid sampling.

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

For curved/wavy physical lace, cloth, or bowed book pages, add **`--unwarp-curved`** (and optionally `--save-unwarped <path>`):

```bash
python3 tools/punchcard_chart_scanner.py \
  --image "<input_image_path>" \
  --type "<punchcard|cross_stitch|filet>" \
  --unwarp-curved \
  --out "<output_dir>/<stem>_unwarped.png" \
  --preview "<output_dir>/<stem>_unwarped_preview.png"
```

What `--unwarp-curved` does automatically (pure Pillow + NumPy, no extra dependencies):
- Auto-detects light-on-dark vs. dark-on-light contrast and strips thin scanner-border edge artifacts.
- Traces & smoothly filters all 4 curved outer boundaries (Top, Bottom, Left, Right) and reports measured edge bow (`edge_bow`).
- Applies a **Coons patch** to straighten all 4 curved edges into a clean padded rectangle and snaps Punchcard Scanner's 4 corner pins directly onto the rectified frame.
- Estimates exact `(cols × rows)` via border 1D FFT autocorrelation and, for physical `filet` lace, uses full-cell phase-invariant sampling (`margin=5%`) with Otsu luminance & bimodal coverage separation to eliminate moiré banding across wavy threads.

The script automatically locates `softwear-lab/punchcard-scanner` (checking the mounted repo, `tools/punchcard-scanner`, or auto-cloning it if missing) and prints JSON to stdout containing `cols`, `rows`, `auto_detect_toast`, `auto_tune_toast`, `sliders`, `output_png`, `preview_png`, and (when `--unwarp-curved` is used) `unwarp_details`.

### 3. Inspect Output & Offer Optional Enhancements

1. Visually inspect `preview_png` with `view_file` to verify corner alignment, straightness (no bowed lines or moiré streaks), and fine detail preservation.
   - If a straight-edge scan shows bowed edges, clipped borders, or diagonal moiré streaks across empty mesh, re-run with **`--unwarp-curved`**.
2. Report to the user:
   - Detected grid size (`cols × rows`) and pattern type
   - Auto-adjusted slider settings (`sliders`) and edge-bow diagnostics (if `--unwarp-curved` was used)
   - Clickable `file://` links to the **1-to-1 binary PNG** (`output_png`) and **side-by-side preview** (`preview_png`)
3. **Ask the user** whether they want to keep this scan or re-scan with:
   - **Curved-Edge Unwarp** (`--unwarp-curved`) — Coons-patch straightening for bowed lace, cloth, or curved book pages
   - **Auto-Enhance Contrast** (`--auto-enhance`) — helpful for dim, hazy, or unevenly shadowed photos
   - **Invert Detection Polarity** (`--invert`) — detect light marks on a dark background
   - **Flip Output Polarity** (`--flip-output`) — swap black/white (`0 ↔ 255`) in the exported 1-bit PNG and preview without changing detection thresholds
   - **Manual overrides** — custom `--cols`, `--rows`, `--threshold`, `--radius`, `--sensitivity`, `--coverage`, or `--margin`

### 4. Optional Re-Scan or Handoff to `kh930-chart-prep`

- Re-run with any requested options (e.g., `--auto-enhance`, `--unwarp-curved`, or `--flip-output`) and inspect the updated `preview_png` visually with `view_file`:
  ```bash
  python3 tools/punchcard_chart_scanner.py \
    --image "<input_image_path>" \
    --type "<punchcard|cross_stitch|filet>" \
    --unwarp-curved \
    --flip-output \
    --out "<output_dir>/<stem>_flipped.png" \
    --preview "<output_dir>/<stem>_flipped_preview.png"
  ```
- Once finalized, the exported 1-to-1 binary PNG can be passed directly to `tools/kh930_chart_prep.py analyze <output_png>` (see the `kh930-chart-prep` skill) for Brother KH-930 200-needle validation, Fair Isle float checks, horizontal mirroring, or KR-850 DBJ separation.
