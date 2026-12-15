# Simple Flat Socks on the Brother KH-930 — Women's EUR 39–40

Single bed only · no ribber · mock-rib hem cuff · short-row heel and toe · one side seam · grafted toe.

All numbers below are for the **example gauge 32 sts × 44 rows / 10 cm** (4-ply sock yarn 75 % wool / 25 % nylon, about T6). **Knit your own swatch first** and recalculate with the formulas in §2, the CLI (`garment_shaping.py sock`) or the **Sock** tab of the Shaping Calculator.

---

## 1. Materials and machine set-up

| Item | Notes |
|---|---|
| Yarn | 4-ply / fingering sock yarn (≈ 420 m per 100 g), 75/25 wool–nylon. About **80–100 g per pair** (crew length). |
| Waste yarn | Smooth cotton of a similar weight in a contrast colour, plus a nylon **ravel cord**. |
| Machine | Brother KH-930, main bed only. The KR-850 is **not needed** (see the optional box in §6). |
| Tools | 1×1 needle pusher, transfer tool, latch tool, cast-on comb + weights, **2–4 claw weights**, tapestry needle. |
| Tension | Cuff **T3** (tight, so the hem folds neatly), leg/foot **T6** (≈ T5–7: whichever gives a firm, elastic fabric in your swatch). |

**Brother needle positions:** A = non-working · B = working · D = upper working · E = holding.
**Holding cam lever:** **H** = needles in E do not knit · **N** = needles in E knit again.

---

## 2. Swatch and recalculation

1. Cast on 40 sts, knit 60 rows at T6, wash and dry flat, then measure **sts/10 cm (S)** and **rows/10 cm (R)**.
2. Use these formulas (they are exactly what the CLI and the web app calculate):

| Quantity | Formula | Example (S 32, R 44) |
|---|---|---|
| Foot length *L* / ball circumference *C* | EUR 39–40 → 25 cm / 23 cm (or measure your own foot) | 25 / 23 cm |
| **Sock stitches N** | N = C × (1 − 0.13) × S/10, rounded to a **multiple of 4** | **64** (L32–R32) |
| Heel/toe half H | N / 2 | 32 |
| Needles held per side k | round(H / 3); the **centre** H − 2k stays in work (the book's 1/3 – 1/3 – 1/3 rule) | 11 / side, **10 centre** |
| Heel rows = toe rows | 4 × k (2k narrowing + 2k widening) | **44** |
| Cup depth d | 2k ÷ (R/10) | 5 cm |
| Cuff rows | even(2 × cuff cm × R/10) — folds to cuff height | **26** (3 cm) |
| Leg rows | even((leg cm − cuff cm) × R/10) | **52** (15 − 3 cm) |
| Foot rows | even((L × 0.96 − d − d/2) × R/10) | **72** |

"even()" means rounding to an even number, so the carriage is always back on the **right** at the start of each section.

---

## 3. How the sock is built

```
 instep half R1–R32 ─┐      ┌─ sole half L32–L1 (heel + toe are knit here)
                     ▼      ▼
   cuff ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   ← mock-rib hem (folded)
   leg  ░░░░░░░░░░░░░░░░░░░░░░
   heel           ░░░░▲▲▲▲░░░░   ← short rows on the sole half only
   foot ░░░░░░░░░░░░░░░░░░░░░░
   toe            ░░░░▲▲▲▲░░░░   ← short rows on the sole half only
        └── live sts grafted across, L1↔R1 … L32↔R32
   one mattress seam joins the edges L32 + R32 (cuff → toe)
```

**Pair tip:** knit sock 1 with the heel on the **left** half (L32–L1) and sock 2 with the heel on the **right** half (R1–R32, which mirrors every needle number). Both seams then run down the **outer** side of the foot.

---

## 4. Step by step (sock 1, heel on the left half)

| Section | RC | Action | Needles in work |
|---|---:|---|---:|
| Cast-on | 000 | Push **every other needle** from L32–R32 to B (1×1, 32 needles). Waste-yarn cast-on, knit ~8 rows waste yarn, 1 row ravel cord. Carriage on the **right**. RC 000. | 32 |
| Cuff | 000 | Main yarn, **T3**: knit **26 rows**. | 32 |
| Cuff | 026 | **Mock-rib hem:** bring the empty (A) needles to B. With the transfer tool, pick up the horizontal **bars of the first main-yarn row** (just above the ravel cord) and hang one bar on each empty needle → hem folded. Set **T6**. | 64 |
| Leg | 026 | Knit **52 rows**. | 64 |
| Heel | 078 | Holding cam lever **H**. Push the instep needles **R1–R32 to E**. Hang claw weights on the heel half. | 32 |
| Heel ▼ | 078–099 | **Narrowing:** before each row, bring **1 needle on the side opposite the carriage to E**, then knit 1 row (table A). | 32 → 10 |
| Heel ▲ | 100–121 | **Widening, "2 down, 1 up":** before each row, push the **2 innermost held needles** on the side opposite the carriage back to D, **knit 1 row**, then put the **outer one back to E** (table B). Knitting it first wraps the stitch automatically, so no holes form. | 10 → 32 |
| Foot | 122 | Push instep needles **R1–R32 from E back to B**. | 64 |
| Foot | 122 | Knit **72 rows**. | 64 |
| Toe | 194 | Instep needles **R1–R32 to E** again (cam lever still H). | 32 |
| Toe ▼▲ | 194–237 | Repeat the heel short rows exactly: tables A + B with **RC + 116**. | 32 → 10 → 32 |
| Finish | 238 | Push the instep needles to D, cam lever **N**. Knit **8 rows waste yarn** on all 64 needles and release from the machine. | 64 |
| Finish | — | **Graft the toe** (Kitchener): fold the piece at the centre and graft the sole live stitches L1–L32 to the instep live stitches R1–R32 (L1↔R1 … L32↔R32), removing the waste yarn as you go. | — |
| Finish | — | **Mattress-stitch** the side seam (edges L32 + R32) from the toe to the top of the cuff. Unpick the cuff waste yarn, weave in the ends, wash and dry flat. | — |

### Table A — narrowing (heel RC 078–099, toe RC 194–215)

| Pair | RC (carriage R) | Hold → E | RC (carriage L) | Hold → E | In work |
|---:|---:|---|---:|---|---:|
| 1 | 78 | L32 | 79 | L1 | 30 |
| 2 | 80 | L31 | 81 | L2 | 28 |
| 3 | 82 | L30 | 83 | L3 | 26 |
| 4 | 84 | L29 | 85 | L4 | 24 |
| 5 | 86 | L28 | 87 | L5 | 22 |
| 6 | 88 | L27 | 89 | L6 | 20 |
| 7 | 90 | L26 | 91 | L7 | 18 |
| 8 | 92 | L25 | 93 | L8 | 16 |
| 9 | 94 | L24 | 95 | L9 | 14 |
| 10 | 96 | L23 | 97 | L10 | 12 |
| 11 | 98 | L22 | 99 | L11 | **10** (L21–L12) |

### Table B — widening "2 down, 1 up" (heel RC 100–121, toe RC 216–237)
The needle in brackets is pushed to D with it, knitted on that row, and then **put back to E**.

| Pair | RC (carriage R) | Back to work (re-hold) | RC (carriage L) | Back to work (re-hold) | In work |
|---:|---:|---|---:|---|---:|
| 1 | 100 | L22 (L23) | 101 | L11 (L12) | 12 |
| 2 | 102 | L23 (L24) | 103 | L10 (L11) | 14 |
| 3 | 104 | L24 (L25) | 105 | L9 (L10) | 16 |
| 4 | 106 | L25 (L26) | 107 | L8 (L9) | 18 |
| 5 | 108 | L26 (L27) | 109 | L7 (L8) | 20 |
| 6 | 110 | L27 (L28) | 111 | L6 (L7) | 22 |
| 7 | 112 | L28 (L29) | 113 | L5 (L6) | 24 |
| 8 | 114 | L29 (L30) | 115 | L4 (L5) | 26 |
| 9 | 116 | L30 (L31) | 117 | L3 (L4) | 28 |
| 10 | 118 | L31 (L32) | 119 | L2 (L3) | 30 |
| 11 | 120 | L32 | 121 | L1 | **32** |

**Sock 2 (heel on the right half):** replace L32…L1 with R1…R32 (L32→R1, L31→R2 … L1→R32), and push **L32–L1** to E instead of R1–R32.

**Easier toe closure (no grafting):** after the waste yarn, rehang the instep stitches onto the sole needles (L1 on top of R1 … L32 on top of R32, wrong sides together), knit 1 row at T10 and bind off with the latch tool. This is quicker, but it leaves a small ridge over the toes.

---

## 5. Fit and troubleshooting

- **Make a trial sock first** (the Fashion Knit Course advises the same). Check: foot length (add or remove foot rows in pairs), heel depth (change k by ±1, which changes the cup by 4 rows), and leg tightness (change N in steps of 4).
- **Holes beside the heel:** make sure the "2 down, 1 up" move happens on *every* widening row, and keep claw weights close under the working needles.
- **Carriage jams at the edges of the held section:** pull the held needles fully to E and hang weights on the working section only.
- **Cuff flares:** knit the hem 1 tension tighter (T2) or 2 rows shorter.
- **Seam feels bulky:** mattress-stitch half a stitch in from each edge using the main yarn.

---

## 6. Optional: Toe-up construction (`--start-from toe`)
If you prefer to knit **toe → cuff** in one continuous piece (no rehanging, and you can adjust leg height to use up the rest of your yarn):
1. Cast on **all 64 needles** (`L32–R32`) with waste yarn + 1 row ravel cord; carriage on the right (`RC 000`).
2. Push the instep half (`R1–R32`) to **E** (cam lever **H**) and knit the **Toe** short rows (Tables A + B, `RC 000–043`).
3. Return `R1–R32` to **B**, knit the **Foot** (`72` rows at T6, `RC 044–115`).
4. Push `R1–R32` to **E** again and knit the **Heel** short rows (`44` rows, `RC 116–159`).
5. Return `R1–R32` to **B**, knit the **Leg** (`52` rows at T6, `RC 160–211`) and **Cuff** (`26` rows at T3, `RC 212–237`), hang the loops of the first T3 row onto the needles to fold the hem, knit 1 loose row (T10) and bind off with the latch tool.
6. Remove the starting ravel cord / waste yarn and **Kitchener-graft the toe** (`L32–L1 ↔ R1–R32`), then mattress-stitch the single side seam from toe to cuff.

---

## 7. Optional: KR-850 real 1×1 rib cuff
Only if you want a stretchier cuff: set the ribber to 1×1 (half pitch **P**), cast on 32 + 32 needles, knit about 30 rows at T3/T3, then transfer the ribber stitches up to the main bed and continue the leg single bed. Everything else stays the same. See `brother_ribber_techniques.pdf` (circular/finished-edge cast-on, Book p. 75).

---

## Appendix — the Fashion Knit Course "open" method
*Regine Faust, "Fashion Knit Course Outline for Hand Knitting Machines", Book pp. 138–141 (PDF pp. 161–164).*

The book knits the stocking **open**: one long strip that is grafted closed afterwards.

1. **Calf/leg:** cast on the full leg circumference and knit the cuff (casing or rib) and the leg (shaped for knee socks).
2. **Split for the heel:** put **¼ of the stitches on each side** onto contrast yarn and drop them; keep knitting the **centre ½ for the instep** up to where the toe starts.
3. **Toe:** short-row on both sides 1 stitch at a time until **⅓ of the needles** is left in the centre, then knit the D-position needles back one by one (the same 1/3 – 1/3 – 1/3 rule as above).
4. **Sole:** keep knitting with the same stitch count as the instep. Shortly before the heel, **increase at each side for a small wedge** (the fit between sole, heel and instep), then put those wedge stitches on contrast yarn.
5. **Heel:** short-row again with ⅓ – ⅓ – ⅓. Knit **4 rows straight**; this edge is later grafted to the side wedges (between "A" and "B" in the book's sketch). Take off on contrast yarn.
6. **Finishing (3 grafts):** graft the calf part vertically; graft the heel to the calf part (open stitches to open stitches); finally graft the sole to the instep.

Compared with the simple method, the open method gives a closer fit with no seam under the foot, but it needs about 3× more grafting. The book also stresses: knit stockings **tighter** than sweaters, expect to knit **3 stockings for your first pair** (one try-out), and remember that Fair Isle legs have very little stretch.
