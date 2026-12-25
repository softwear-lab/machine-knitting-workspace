# Waffle Stitch — Brother KH-930 + KR-850

**Waffle stitch** produces a cushioned, dimensional grid of recessed pockets framed by raised vertical knit ribs and horizontal purl/tuck ridges. On a **Brother KH-930** (4.5 mm standard gauge, original electronics) paired with a **KR-850 ribber**, it can be knitted in three ways depending on whether you want a thick thermal double-bed fabric or a lighter single-bed textured knit.

![Waffle Stitch example square swatch](../assets/waffle-stitch-square.svg)

---

## Custom Chart & Technical Diagrams

| Asset | File | Purpose |
| --- | --- | --- |
| Example Square SVG | [`waffle-stitch-square.svg`](../assets/waffle-stitch-square.svg) | Visual swatch preview of the knitted waffle grid |
| KH-930 1-Bit Chart (24×24) | [`waffle-stitch-chart.png`](../assets/waffle-stitch-chart.png) | Bit-exact 1-bit PNG (6×6 repeats) for `img2track` / BrotherLink / PDD1 |
| Minimal 4×4 Repeat (1-Bit) | [`waffle-stitch-repeat-4x4.png`](../assets/waffle-stitch-repeat-4x4.png) | 4×4 1-bit repeat tile for tiling or manual `INPUT` entry (`901`–`998`) |
| Numbered Stitch Chart SVG | [`waffle-stitch-chart.svg`](../assets/waffle-stitch-chart.svg) | Brother-style bottom-up tuck selection grid (`D` = Knit, `B` = Tuck) |
| Double-Bed Setup Diagram SVG | [`waffle-stitch-diagram.svg`](../assets/waffle-stitch-diagram.svg) | 1×1 rib needle layout, carriage settings, and 4-row stitch sequence |

### KH-930 4×4 Tuck Chart

In Brother KH-930 tuck mode, **selected needles (`■`, position `D`) knit** and **unselected needles (`□`, position `B`) tuck**.

```text
Row 4 (top):    ■ ■ ■ ■   (all knit — closes tuck loops, horizontal ridge)
Row 3:          ■ □ ■ ■   (col 2 tucks — 2nd tuck pass)
Row 2:          ■ □ ■ ■   (col 2 tucks — 1st tuck pass)
Row 1 (bottom): ■ ■ ■ ■   (all knit — horizontal ridge)
```

![Waffle Stitch KH-930 1-bit tuck chart](../assets/waffle-stitch-chart.svg)

### Double-Bed Needle & Carriage Diagram

![Brother KH-930 and KR-850 double-bed waffle rib diagram](../assets/waffle-stitch-diagram.svg)

---

## Method 1: Automated Double-Bed "Thermal" Waffle (KH-930 + KR-850)

The KH-930 continues to select needles electronically while coupled to the KR-850 connecting arm (*Brother Ribber Techniques*, p. 19 `#10 Tucking pattern`), so you can leave both carriages set and knit continuously without flipping cam levers every 2 rows.

1. **Needle arrangement**:
   - **1×1 Rib** (`Half-pitch lever = P`, `Racking = 5`, alternating needles in `B` on KH and KR) — classic stretchy thermal Henley waffle (fingering / 4-ply yarn).
   - **Full Needle Rib** (`Half-pitch lever = H`, `Racking = 5`, all needles in `B` on both beds) — denser, more sculptural grid (use fine 2/28–2/30 cone yarn at loose tension).
2. **Pattern on KH-930 console (original electronics)**:
   - **Custom 4×4 repeat**: Load [`waffle-stitch-chart.png`](../assets/waffle-stitch-chart.png) (or [`waffle-stitch-repeat-4x4.png`](../assets/waffle-stitch-repeat-4x4.png)) into slot `901`–`998`, or enter the 4×4 grid directly via console `INPUT`.
   - **Custom 2×4 all-needle 1×1 rib waffle** (console `INPUT` into `901`): 2 stitches × 4 rows where **Rows 1–2 = `■ ■`** (all KH needles knit) and **Rows 3–4 = `□ □`** (all KH needles tuck while KR knits between them).
   - **Built-in Stitch World I ROM options**:
     - **`282`** *(4×4, Stitch World I p. 71 / chart p. 168)* — square waffle grid.
     - **`277`** *(3×3, p. 70 / chart p. 167)* — 2 knit columns framing a 2-row tuck pocket.
     - **`256`** *(2×3, p. 66 / chart p. 165)* — fine micro-waffle.
3. **Carriage settings**:
   - **KR-850 ribber**: Plain knit continuously (**both outer cam levers at `N`**, slide levers at `I`).
   - **KH-930 main bed**: Set Change Knob to **`KC I`** *(keeps end-needle selection ON so selvedges knit cleanly)*, make 1 preselection pass, then push **both `TUCK` buttons IN** and knit continuously.

---

## Method 2: Manual Double-Bed Waffle Rib (No Electronics Needed)

Classic machine-knit waffle rib worked purely mechanically on **1×1 Rib**:

1. Cast on in **1×1 Rib** (`Half-pitch = P`, `Rack = 5`), knit a few plain rib rows, and set tension **1–2 numbers looser** than your normal 1×1 rib tension.
2. **Rows 1–2 (Plain)**: Both KH-930 and KR-850 set to plain knit (`N`).
3. **Rows 3–4 (Tuck)**: Engage **Tuck in both directions on ONE bed only** for 2 passes:
   - **KH-930 side**: Push **both `TUCK` buttons IN** for 2 passes, then press `N` (release) for 2 passes; **or**
   - **KR-850 side**: Flip both outer KR levers from `N` down to **`P` (Tuck)** for 2 passes, then back to `N` for 2 passes (*Brother Ribber Techniques*, p. 14).
4. Repeat Rows 1–4.

> **Important limit**: Keep consecutive tuck passes to **2 rows maximum** on 4.5 mm standard-gauge hooks. Tucking 3–4 rows across all active needles overloads the latches and causes carriage jams.

---

## Method 3: Single-Bed KH-930 Waffle Tuck (Lighter Fabric, No Ribber)

For a lighter, drapier waffle fabric on the **KH-930 main bed alone**:

1. Program the custom 4×4 repeat ([`waffle-stitch-chart.png`](../assets/waffle-stitch-chart.png)) into a user slot (`901`–`998`), or select built-in Stitch World I **`282`** (square waffle), **`277`** (3×3 waffle), **`256`** (2×3 fine waffle), or **`289`** (4×3 open-tuck waffle with every 4th needle out of work in `A` position, p. 73 / chart p. 168).
2. Set Change Knob to **`KC I`**, knit 1 preselection pass, push **both `TUCK` buttons IN**, and bring the sinker-plate **rubber wheels forward** into working position.
3. The **purl side (facing you on the bed)** displays the raised square waffle grid.

---

## Yarn, Tension & Weighting Notes

- **Yarn weight**: Best in **2/28 or 2/30 (2–3 strands)** or smooth **fingering / 4-ply** wool or cotton. DK yarn is usually too bulky once 2 tuck loops accumulate in the hooks.
- **Gauge behavior**: Tuck stitches spread horizontally and shorten vertically — expect finished fabric to be **20–35% wider** and require **more rows per 10 cm** than plain stockinette or 1×1 rib. Always wash/steam and relax a swatch before running `tools/garment_shaping.py`.
- **Weights**: Hang the full ribber comb with even barrel weights plus **wire-loop edge weights** on both selvedges to prevent tuck loops from lifting off the needles.
