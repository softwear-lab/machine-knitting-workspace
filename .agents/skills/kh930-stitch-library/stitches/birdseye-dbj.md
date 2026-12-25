# 2-Color Birdseye Double-Bed Jacquard (`KRC` + `lili`) — Brother KH-930 + KR-850

**Double-Bed Jacquard (DBJ)** with **birdseye backing** produces a flat, reversible, float-free 2-color patterned fabric. The **KH-930** natively handles 2-color separation via its built-in **`KRC`** variation key (no pre-separation needed!), while the **KR-850 `lili` buttons** automatically alternate every other ribber needle to knit a neat 1×1 speckled birdseye back.

![2-Color Birdseye DBJ example square swatch](../assets/birdseye-dbj-square.svg)

---

## Custom Chart & Technical Diagrams

| Asset | File | Purpose |
| --- | --- | --- |
| Example Square SVG | [`birdseye-dbj-square.svg`](../assets/birdseye-dbj-square.svg) | Split preview showing 2-color diamond front & birdseye backing |
| KH-930 1-Bit Chart (24×24) | [`birdseye-dbj-chart.png`](../assets/birdseye-dbj-chart.png) | Unseparated 1-bit 2-color PNG for native KH-930 `KRC` mode |
| Numbered Stitch Chart SVG | [`birdseye-dbj-chart.svg`](../assets/birdseye-dbj-chart.svg) | Brother-style bottom-up 2-color motif chart (8×8 repeat) |
| Double-Bed Setup Diagram SVG | [`birdseye-dbj-diagram.svg`](../assets/birdseye-dbj-diagram.svg) | Even-needle `H/5` setup, `KRC` + `PART` + `lili`, and 4-pass row cycle |

![2-Color DBJ unseparated 1-bit motif chart](../assets/birdseye-dbj-chart.svg)

![Brother KH-930 and KR-850 2-Color Birdseye DBJ diagram](../assets/birdseye-dbj-diagram.svg)

---

## Setup & Knitting Steps (Original Electronics — Native `KRC` Mode)

*Reference: Brother KH-930 User Guide, p. 49 `KRC Key`; KR-850 Manual, p. 38 `Multi-colour pattern`.*

1. **Needle arrangement**:
   - **Full Needle Rib** (`Half-pitch lever = H`, `Racking = 5`).
   - **CRITICAL**: Put an **EVEN number of needles** in work on the **KR-850 ribber** so the `lili` cam alternates cleanly on every pass.
2. **Program KH-930 console**:
   - Load any unseparated 2-color 1-bit motif (e.g., [`birdseye-dbj-chart.png`](../assets/birdseye-dbj-chart.png) or any Stitch World I Fair Isle pattern) into the KH-930.
   - Press the **`KRC`** variation key ON. *(The KH-930 automatically splits each design row into 2 passes for Color A + 2 passes for Color B.)*
3. **Carriage settings**:
   - **KH-930 main bed**: Change Knob = **`KC I`**, knit 1 preselection pass right-to-left (to the color changer on the left), then press **both `PART` (Slip) buttons IN**.
   - **KR-850 ribber**: Both outer cam levers = **`N`**, slide levers = **`I`**, and **both `lili` buttons pushed IN** (change knob set to the `lili` / multi-color mark).
4. **4-Pass Design Row Cycle** (with KRC-830 / KRC-900 color changer on the left, or manual yarn swap on the left):
   - **Passes 1–2 (`→` then `←`) — Color A**: KH knits background (`□`) stitches; KR `lili` alternates even/odd needles.
   - **Change to Color B on the left**.
   - **Passes 3–4 (`→` then `←`) — Color B**: KH knits pattern (`■`) stitches; KR `lili` alternates even/odd needles.
   - **Change back to Color A on the left** and repeat.

### 3- or 4-Color DBJ (Pre-Separated)
For 3–4 colors, turn **`KRC` OFF** on the KH-930 and generate a pre-separated chart with `tools/kh930_chart_prep.py dbj-sep design.png --colors 3 --mode pairs --mirror` (see the `kh930-chart-prep` skill).

---

## Yarn, Tension & Weighting Notes

- **Yarn weight**: **Fine cone yarn** (`2/28`–`2/30` 1–2 strands, or 2-ply wool). Because every design row knits 2 full layers, 4-ply yarn creates a very thick coat-weight fabric.
- **Aspect ratio**: Native `KRC` knits 4 passes per design row (2 per color), which slightly elongates motifs vertically unless you compensate with `kh930_chart_prep.py` or a swatch test.
- **Selvedges & weights**: Hang generous even weights on the cast-on comb plus edge weights. Keep `KC I` engaged so end needles lock both layers cleanly at the edges.
