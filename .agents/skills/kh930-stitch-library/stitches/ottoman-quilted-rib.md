# Ottoman / Quilted Blister Rib — Brother KH-930 + KR-850

**Ottoman / Quilted Blister Rib** produces a plush, padded, dimensional fabric made of staggered raised pillows ("blisters") anchored to a smooth ribber backing. On the **KH-930 + KR-850**, the main bed selectively knits and slips under electronic `KC I` + `PART` control while the ribber knits continuously behind it, encasing all floats neatly between the two layers.

![Ottoman / Quilted Blister Rib example square swatch](../assets/ottoman-quilted-rib-square.svg)

---

## Custom Chart & Technical Diagrams

| Asset | File | Purpose |
| --- | --- | --- |
| Example Square SVG | [`ottoman-quilted-rib-square.svg`](../assets/ottoman-quilted-rib-square.svg) | Visual swatch preview of staggered quilted blister pillows |
| KH-930 1-Bit Chart (24×24) | [`ottoman-quilted-rib-chart.png`](../assets/ottoman-quilted-rib-chart.png) | Bit-exact 1-bit PNG (3×3 repeats of 8×8 staggered blister motif) |
| Numbered Stitch Chart SVG | [`ottoman-quilted-rib-chart.svg`](../assets/ottoman-quilted-rib-chart.svg) | Brother-style bottom-up slip chart (`D` = Knit, `B` = Slip) |
| Double-Bed Setup Diagram SVG | [`ottoman-quilted-rib-diagram.svg`](../assets/ottoman-quilted-rib-diagram.svg) | Full-needle `H/5` setup, KH `KC I` + `PART` over KR `N` |

![Ottoman / Quilted Blister KH-930 1-bit slip chart](../assets/ottoman-quilted-rib-chart.svg)

![Brother KH-930 and KR-850 Ottoman / Quilted Blister diagram](../assets/ottoman-quilted-rib-diagram.svg)

---

## Setup & Knitting Steps (Original Electronics)

*Reference: Brother Ribber Techniques, p. 33 `#20 Quilting pattern`.*

1. **Needle arrangement**: **Full Needle Rib** (`Half-pitch lever = H`, `Racking = 5`, all needles in `B` on both beds).
2. **Load pattern on KH-930**:
   - Transfer [`ottoman-quilted-rib-chart.png`](../assets/ottoman-quilted-rib-chart.png) (or enter the 8×8 repeat via console `INPUT` into `901`–`998`):
     - **Rows 1–3**: `□ □ □ □ ■ ■ ■ ■` (left 4 needles slip on KH while KR knits behind them; right 4 knit both beds)
     - **Row 4**: `■ ■ ■ ■ ■ ■ ■ ■` (all KH needles knit — locks the blister pocket)
     - **Rows 5–7**: `■ ■ ■ ■ □ □ □ □` (staggered blister on right 4 needles)
     - **Row 8**: `■ ■ ■ ■ ■ ■ ■ ■` (all KH needles knit — locks the blister pocket)
   - *(Tip: Engage the KH-930 **Double Length** variation key to make taller, puffier 6-row quilted pockets!)*
3. **Carriage settings**:
   - **KR-850 ribber**: Plain knit continuously (**both outer levers at `N`**, slide levers at `I`).
   - **KH-930 main bed**: Set Change Knob to **`KC I`** (keeps end needles knitting cleanly), make 1 preselection pass, then push **both `PART` (Slip) buttons IN**.
4. **Knit continuously**: Where KH needles are unselected (`□`), KH slips while KR knits extra rows underneath — creating raised quilted blisters on the KR side and clean pocketed dimples on the KH side.

### Two-Color Blister Variation
Change yarn color every **4 rows** (at the all-knit lock row, or every 2 rows with KRC-830/900) so the puffed blisters pop in a contrasting color against the lock lines!

---

## Yarn, Tension & Weighting Notes

- **Yarn weight**: **Fine cone yarn** (`2/28`–`2/30` 1–2 strands) or smooth light 3-ply; bulky yarns become stiff in full-needle quilted structures.
- **Tension**: Typically `KH 3–4 / KR 3–4`. Slightly looser tension on the KR backing lets the blister pockets puff out more dramatically.
- **Weights**: Hang full ribber comb weights plus claw weights at the edges; check after the first 8 rows that slipped KH stitches clear smoothly on the all-knit lock rows.
