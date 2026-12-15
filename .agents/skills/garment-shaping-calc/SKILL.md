---
name: garment-shaping-calc
description: Calculates machine-knitting gauge metrics and Brother KH-930 / KR-850 row-by-row garment shaping schedules (sleeves, waist/hip tapers, raglan/V-neck slopes, short-row shoulders, curved armholes/necklines) plus complete simple flat single-bed sock patterns (short-row heel/toe, EUR sizes). Use whenever converting swatch gauge and measurements into Brother needle counts and row-counter schedules, or when the user wants to knit socks on the KH-930.
---

# Brother KH-930 + KR-850 Garment Gauge & Shaping Calculator

Use `tools/garment_shaping.py` (also on `PATH` as `garment_shaping.py`) to convert washed/blocked swatch gauge and target measurements into exact Brother needle positions (`L`–`R`) and Row Counter (`RC`) schedules.

## Core Conventions

- Always ask for or confirm **blocked swatch gauge** (stitches and rows per 10 cm, noting whether single-bed stockinette, Fair Isle, tuck, or KR-850 rib/DBJ).
- **200-needle bed check**: Warn immediately if any piece exceeds 200 stitches wide (L100–R100); suggest splitting panels or checking gauge.
- **Even needle counts for KR-850**: When transitioning from/to KR-850 `lili` DBJ or balanced 1×1/2×2 rib, check ribber needle parity.
- **Course reference**: For garment drafting theory, ease allowances, sleeve caps, and neckband ratios, consult Regine Faust's *Fashion Knit Course Outline for Hand Knitting Machines* (if available in your reference library).

## CLI Workflow (`tools/garment_shaping.py`)

### 1. Swatch gauge & aspect ratio
```bash
python3 tools/garment_shaping.py gauge --stitches 32 --rows 44
```
Prints `sts/cm`, `rows/cm`, stitch aspect ratio (useful for `kh930_chart_prep.py --aspect-compensate`), and max 200-needle single-piece width in cm.

### 2. Even taper schedule (sleeves, waist/hip, raglan, V-neck)
```bash
python3 tools/garment_shaping.py taper \
  --sts-per-10cm 32 --rows-per-10cm 44 \
  --start-cm 20 --end-cm 35 --length-cm 36 \
  --both-sides --start-row 0
```
Can also take exact `--start-sts`, `--end-sts`, and `--total-rows`. Outputs both a concise Brother interval summary (e.g., `every 6 rows x 8, every 7 rows x 16`) and the full Row Counter (`RC`) table.

### 3. Sloped shoulder short-row holding schedule (Holding Cam `H`)
```bash
python3 tools/garment_shaping.py shoulder \
  --sts-per-10cm 32 --rows-per-10cm 44 \
  --width-cm 11.5 --drop-cm 2.8 --start-row 180
```
Outputs the exact needles to bring to `E` position on the side opposite the carriage every 2 rows, remembering to wrap the first held needle to avoid holes.

### 4. Curved armhole or half-neckline shaping
```bash
python3 tools/garment_shaping.py curve \
  --sts-per-10cm 32 --rows-per-10cm 44 \
  --width-cm 5 --height-cm 6 --start-row 120
```
Outputs a smooth stepped bind-off / holding / single-decrease schedule every 2 rows for one side of an armhole or round neck.

### 5. Simple flat socks (single bed, no ribber)
```bash
python3 tools/garment_shaping.py sock --stitches 32 --rows 44 --eu-size 39-40 \
  [--foot-length-cm 25 --foot-circ-cm 23] [--ease 13] [--leg-cm 15] [--cuff-cm 3] \
  [--heel-side left|right] [--start-from cuff|toe] [--markdown | --json]
```
Prints N, heel/toe hold counts, the section row counts and the full cumulative RC schedule (cuff-down: cast-on → mock-rib hem → leg → short-row heel → foot → short-row toe → waste yarn → graft → seam; or `--start-from toe` toe-up: cast-on all N → short-row toe → foot → short-row heel → leg → folded cuff → graft starting toe → seam).

**Construction conventions (keep CLI, web app and pattern consistent):**
- N = foot circumference × (1 − ease) × sts/cm, rounded to a **multiple of 4**. Heel and toe are worked on **one half (N/2)** while the instep half waits in **E** (holding cam lever H).
- Hold k = round(N/2 ÷ 3) needles per side (centre ≥ 4), using the 1/3 – 1/3 – 1/3 rule from the Fashion Knit Course (Book pp. 138–141 / PDF pp. 161–164). Narrow by 1 needle opposite the carriage every row; widen with **"2 down, 1 up"** (no holes). Heel rows = toe rows = 4k.
- All plain sections use even row counts so the carriage is always on the **right** at each section start.
- Foot rows = even((foot length × 0.96 − cup depth × 1.5) × rows/cm), where cup depth = 2k ÷ rows/cm.
- EUR size table (foot length / ball circumference, cm): 35-36 22.5/20.5 · 37-38 24/21.5 · 39-40 25/23 · 41-42 26.5/24 · 43-44 28/25 · 45-46 29.5/26.
- The logic is mirrored 1:1 in the web app's `sock.js` (`SockPlan.compute`); change both together.
- Full printable pattern with tables, troubleshooting, an optional KR-850 cuff and the book's "open" method appendix: [`references/simple-sock-kh930.md`](references/simple-sock-kh930.md).

## Presentation Tips

- Present shaping instructions as a clean, printable **Row Counter (`RC`) table** showing `RC`, `Action`, `Needle Range (L–R)`, and `Running Stitch Count`.
- For visual garment schematics or interactive calculators, pair with the `generative_ui` skill.
