---
name: kh930-stitch-library
description: Growing stitch-structure library for the Brother KH-930 main bed and KR-850 ribber (original electronics first). Showcases each stitch with an SVG example square swatch and links to dedicated per-stitch guides, bit-exact 1-bit KH-930 charts, and Brother-style SVG knitting diagrams. Use whenever the user asks how to knit a specific stitch structure (such as waffle stitch) on the KH-930/KR-850 or wants to save a new stitch recipe to the library.
---
# Brother KH-930 + KR-850 Stitch Library

A modular reference library of machine-knitting stitch structures for the **Brother KH-930** (4.5 mm standard gauge, original electronics preferred) and **KR-850 ribber**. Each stitch lives in its own guide under `stitches/` with matching 1-bit KH-930 charts and SVG diagrams under `assets/`.

---

## Stitch Showcase (Example Squares)

| Stitch | Example Square | Bed Setup | Repeat | Guide & Assets |
| --- | :---: | --- | --- | --- |
| **Waffle Stitch** | ![Waffle Stitch example square](assets/waffle-stitch-square.svg) | Double-bed (1×1 / FNR) or Single-bed Tuck | 4×4 (custom) · 2×4 (1×1 rib) · ROM `282`/`277`/`256` | [Guide](stitches/waffle-stitch.md) · [1-bit PNG](assets/waffle-stitch-chart.png) · [Chart SVG](assets/waffle-stitch-chart.svg) · [Diagram SVG](assets/waffle-stitch-diagram.svg) |
| **Fisherman's Rib (Full Brioche)** | ![Fisherman's Rib example square](assets/fishermans-rib-square.svg) | Double-bed 1×1 Rib (`P / 5`) | 2-row opposing tuck cycle | [Guide](stitches/fishermans-rib.md) · [Diagram SVG](assets/fishermans-rib-diagram.svg) |
| **Half-Fisherman's / English Rib** | ![English Rib example square](assets/english-rib-square.svg) | Double-bed 1×1 Rib (`P / 5`) | 2-row 1-way tuck cycle | [Guide](stitches/english-rib.md) · [Diagram SVG](assets/english-rib-diagram.svg) |
| **Racked English Rib (Zigzag)** | ![Racked English Rib example square](assets/racked-english-rib-square.svg) | Double-bed 1×1 Rib (`H / 5↔4`) | 4-row racked English rib cycle | [Guide](stitches/racked-english-rib.md) · [Diagram SVG](assets/racked-english-rib-diagram.svg) |
| **Milano / Ponte di Roma** | ![Milano / Ponte di Roma example square](assets/milano-ponte-square.svg) | Double-bed Full Needle (`H / 5`) | 3-row Milano · 4-row Ponte | [Guide](stitches/milano-ponte.md) · [Diagram SVG](assets/milano-ponte-diagram.svg) |
| **Ripple / Pin-Tuck Stitch** | ![Ripple / Pin-Tuck example square](assets/ripple-pin-tuck-square.svg) | Double-bed Full Needle (`H / 5`) | 8-row cycle (4 FNR + 4 KH welt) | [Guide](stitches/ripple-pin-tuck.md) · [Diagram SVG](assets/ripple-pin-tuck-diagram.svg) |
| **Ottoman / Quilted Blister Rib** | ![Ottoman / Quilted Blister example square](assets/ottoman-quilted-rib-square.svg) | Double-bed Full Needle (`H / 5`) | 8×8 staggered slip blister | [Guide](stitches/ottoman-quilted-rib.md) · [1-bit PNG](assets/ottoman-quilted-rib-chart.png) · [Chart SVG](assets/ottoman-quilted-rib-chart.svg) · [Diagram SVG](assets/ottoman-quilted-rib-diagram.svg) |
| **2×2 Industrial & Shaker Rib** | ![2×2 Industrial Rib example square](assets/industrial-2x2-rib-square.svg) | Double-bed 2×2 Industrial (`H / 5`) | 2-work / 1-empty · optional KR `P` | [Guide](stitches/industrial-2x2-rib.md) · [Diagram SVG](assets/industrial-2x2-rib-diagram.svg) |
| **2-Color Birdseye DBJ (`KRC` + `lili`)** | ![2-Color Birdseye DBJ example square](assets/birdseye-dbj-square.svg) | Double-bed Full Needle (`H / 5`, even KR) | 8×8 motif · native `KRC` + `lili` | [Guide](stitches/birdseye-dbj.md) · [1-bit PNG](assets/birdseye-dbj-chart.png) · [Chart SVG](assets/birdseye-dbj-chart.svg) · [Diagram SVG](assets/birdseye-dbj-diagram.svg) |
| **Honeycomb Tuck Stitch** | ![Honeycomb Tuck example square](assets/honeycomb-tuck-square.svg) | Single-bed KH-930 (`KC I` + `TUCK`) | 4×6 staggered 2-row tuck · ROM `255`/`260`/`263` | [Guide](stitches/honeycomb-tuck.md) · [1-bit PNG](assets/honeycomb-tuck-chart.png) · [Chart SVG](assets/honeycomb-tuck-chart.svg) |
| **Mock Cable / Tuck-Lace Rib** | ![Mock Cable / Tuck-Lace example square](assets/mock-cable-tuck-lace-square.svg) | Single-bed KH-930 (`KC II` + `TUCK`, every 4th needle in `A`) | 4×6 open-tuck · ROM `284`/`286`/`288` | [Guide](stitches/mock-cable-tuck-lace.md) · [1-bit PNG](assets/mock-cable-tuck-lace-chart.png) · [Chart SVG](assets/mock-cable-tuck-lace-chart.svg) |
| **Linen / Woven Slip Stitch (Tweed)** | ![Linen / Woven Slip example square](assets/linen-woven-slip-square.svg) | Single-bed KH-930 (`KC I` + `PART`) | 2×2 staggered slip · ROM `299`–`345` | [Guide](stitches/linen-woven-slip.md) · [1-bit PNG](assets/linen-woven-slip-chart.png) · [Chart SVG](assets/linen-woven-slip-chart.svg) |
| **Mock Moss / Seed Stitch** | ![Mock Moss / Seed example square](assets/mock-moss-seed-square.svg) | Single-bed KH-930 (`KC I` + `TUCK` or `PART`) | 2×4 staggered 1-row tuck | [Guide](stitches/mock-moss-seed.md) · [1-bit PNG](assets/mock-moss-seed-chart.png) · [Chart SVG](assets/mock-moss-seed-chart.svg) |
| **Thread Lace & Punch Lace** | ![Thread / Punch Lace example square](assets/thread-punch-lace-square.svg) | Single-bed KH-930 (`KC I` + `MC`, 2 yarns) | 6×6 diamond · ROM `350`–`386` | [Guide](stitches/thread-punch-lace.md) · [1-bit PNG](assets/thread-punch-lace-chart.png) · [Chart SVG](assets/thread-punch-lace-chart.svg) |

---

## How to Use This Library

1. **Looking up a stitch**: Find the stitch in the **Stitch Showcase** table above and open its dedicated file in `stitches/<stitch-slug>.md` for needle arrangements, Brother KH-930 console/ROM pattern numbers, KR-850 carriage cam settings, and gauge/weighting notes.
2. **Preparing a wider or tiled KH-930 bitmap**: Pass any `assets/<stitch-slug>-chart.png` (or minimal repeat PNG) through `tools/kh930_chart_prep.py` (see the `kh930-chart-prep` skill) to tile across your target needle width, preview gauge aspect ratio, or inspect floats.

---

## Convention for Adding New Stitches

Whenever adding a new stitch to this skill, keep each stitch modular and self-contained:

1. **Dedicated stitch guide**: Create `stitches/<stitch-slug>.md` containing:
   - Overview and fabric behavior (stretch, width spread, right side vs. wrong side)
   - Original-electronics KH-930 / KR-850 instructions (built-in Stitch World I ROM options, custom `INPUT` / 1-bit chart options, and manual ribber methods where applicable)
   - Needle arrangement (`P`/`H` half-pitch, racking number, working needle positions `A`/`B`/`D`/`E`) and carriage cam settings (`N`, `KC I`/`KC II`, `TUCK`, `PART`, `MC`, `P`/`N` ribber levers)
   - Embedded links to the stitch's custom chart and SVG diagrams
   - Yarn weight, tension, weighting, and troubleshooting tips
2. **Per-stitch visual & machine assets** in `assets/`:
   - `assets/<stitch-slug>-square.svg` — `240×240` square SVG swatch illustrating the knitted fabric texture for the main `SKILL.md` showcase table
   - `assets/<stitch-slug>-chart.png` — bit-exact 1-bit PNG ready for KH-930 upload (`img2track`, BrotherLink, PDD1)
   - `assets/<stitch-slug>-chart.svg` — Brother-style numbered bottom-up stitch chart SVG with repeat box and legend
   - `assets/<stitch-slug>-diagram.svg` — technical bed/needle/carriage diagram SVG (when ribber or multi-step carriage settings are involved)
3. **Register in the Showcase**: Add a new row to the **Stitch Showcase (Example Squares)** table in this `SKILL.md` displaying `![<Stitch Name> example square](assets/<stitch-slug>-square.svg)` and linking to the guide and assets.
