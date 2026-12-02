---
name: garment-shaping-calc
description: Calculates machine-knitting gauge metrics and Brother KH-930 / KR-850 row-by-row garment shaping schedules (sleeves, waist/hip tapers, raglan/V-neck slopes, short-row shoulders, curved armholes/necklines). Use whenever converting swatch gauge and measurements into Brother needle counts and row-counter schedules.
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

## Presentation Tips

- Present shaping instructions as a clean, printable **Row Counter (`RC`) table** showing `RC`, `Action`, `Needle Range (L–R)`, and `Running Stitch Count`.
- For visual garment schematics or interactive calculators, pair with the `generative_ui` skill.
