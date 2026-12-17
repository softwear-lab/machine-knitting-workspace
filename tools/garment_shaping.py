#!/usr/bin/env python3
"""Brother KH-930 + KR-850 garment gauge and row-by-row shaping calculator.

Supports:
  - gauge:    Compute stitches/cm, rows/cm, and stitch aspect ratio from a swatch.
  - taper:    Distribute increases/decreases evenly across a row span (sleeves, waist, raglan, V-neck).
  - shoulder: Compute Brother short-row holding schedule for sloped shoulders.
  - curve:    Compute stepped bind-off + decrease shaping for armholes or round necklines.
  - sock:     Full RC schedule for a simple flat single-bed sock (mock-rib cuff, short-row
              heel & toe on half the needles, one side seam, grafted toe).
"""

from __future__ import annotations

import argparse
import json
import math
from typing import Dict, List, Optional, Tuple

KH930_MAX_NEEDLES = 200


def distribute_shaping(total_steps: int, total_rows: int, start_row: int = 0) -> List[Tuple[int, int]]:
    """Distribute `total_steps` evenly over `total_rows` using Bresenham-like spacing.

    Returns list of (interval_rows, count_of_times) and exact row numbers.
    """
    if total_steps <= 0 or total_rows <= 0:
        return []
    base = total_rows // total_steps
    rem = total_rows % total_steps
    intervals: List[int] = []
    # Spread remainder intervals evenly
    acc = 0
    for _ in range(total_steps):
        acc += rem
        if acc >= total_steps:
            intervals.append(base + 1)
            acc -= total_steps
        else:
            intervals.append(base)

    # Group consecutive intervals and return (row_counter, step_index)
    rows: List[Tuple[int, int]] = []
    cur = start_row
    for idx, step in enumerate(intervals, start=1):
        cur += step
        rows.append((cur, idx))
    return rows


def cmd_gauge(args: argparse.Namespace) -> int:
    sts_per_cm = args.stitches / args.width_cm
    rows_per_cm = args.rows / args.height_cm
    aspect = rows_per_cm / sts_per_cm
    max_width_cm = KH930_MAX_NEEDLES / sts_per_cm
    print(f"Swatch: {args.stitches} sts / {args.width_cm} cm, {args.rows} rows / {args.height_cm} cm")
    print(f"Gauge:  {sts_per_cm:.3f} sts/cm ({sts_per_cm * 10:.1f} sts/10cm)")
    print(f"        {rows_per_cm:.3f} rows/cm ({rows_per_cm * 10:.1f} rows/10cm)")
    print(f"Aspect ratio (rows/sts per unit): {aspect:.3f} (1 stitch is {aspect:.2f}x wider than 1 row is tall)")
    print(f"Max KH-930 single-piece width (200 needles): {max_width_cm:.1f} cm")
    return 0


def cmd_taper(args: argparse.Namespace) -> int:
    sts_per_cm = args.sts_per_10cm / 10.0
    rows_per_cm = args.rows_per_10cm / 10.0

    start_sts = args.start_sts if args.start_sts is not None else int(round(args.start_cm * sts_per_cm))
    end_sts = args.end_sts if args.end_sts is not None else int(round(args.end_cm * sts_per_cm))
    total_rows = args.total_rows if args.total_rows is not None else int(round(args.length_cm * rows_per_cm))

    if args.both_sides and (end_sts - start_sts) % 2 != 0:
        end_sts += 1 if end_sts > start_sts else -1

    diff = end_sts - start_sts
    action = "Increase" if diff > 0 else "Decrease"
    steps = abs(diff) // (2 if args.both_sides else 1)

    if max(start_sts, end_sts) > KH930_MAX_NEEDLES:
        print(f"WARNING: {max(start_sts, end_sts)} needles exceeds KH-930 200-needle bed!")

    print(f"Start: {start_sts} sts (L{start_sts // 2}–R{start_sts - start_sts // 2}) -> End: {end_sts} sts over {total_rows} rows")
    side_note = "each side (2 sts per shaping row)" if args.both_sides else "one side (1 st per shaping row)"
    print(f"Shaping: {action} 1 st {side_note}, {steps} time(s) total")

    if steps == 0:
        print("Knit straight (no shaping needed).")
        return 0

    if steps > total_rows:
        per_row = steps / total_rows
        print(f"Note: Steep taper ({per_row:.2f} sts/side per row) — requires multi-stitch bind-off/decreases.")
        return 0

    schedule = distribute_shaping(steps, total_rows, start_row=args.start_row)
    # Summarize intervals cleanly
    prev = args.start_row
    intervals = []
    for r, _ in schedule:
        intervals.append(r - prev)
        prev = r
    from collections import Counter
    counts = Counter(intervals)
    summary = ", ".join(f"every {k} rows x {v}" for k, v in sorted(counts.items()))
    print(f"Brother summary: {summary}")
    print("Row Counter (RC) schedule:")
    cur_sts = start_sts
    delta = (2 if args.both_sides else 1) * (1 if diff > 0 else -1)
    for r, idx in schedule:
        cur_sts += delta
        print(f"  RC {r:03d}: {action} #{idx:02d} -> {cur_sts} sts")
    return 0


def cmd_shoulder(args: argparse.Namespace) -> int:
    sts_per_cm = args.sts_per_10cm / 10.0
    rows_per_cm = args.rows_per_10cm / 10.0
    shoulder_sts = args.sts if args.sts is not None else int(round(args.width_cm * sts_per_cm))
    slope_rows = args.rows if args.rows is not None else max(2, int(round(args.drop_cm * rows_per_cm)))
    # Short-row passes occur every 2 rows
    passes = max(1, slope_rows // 2)
    base = shoulder_sts // passes
    rem = shoulder_sts % passes
    groups = [base + (1 if i < rem else 0) for i in range(passes)]

    print(f"Shoulder width: {shoulder_sts} sts | Slope height: {slope_rows} rows ({passes} short-row turns)")
    print("Brother KH-930 Holding (H) cam schedule (place needles in E on side opposite carriage):")
    rc = args.start_row
    held = 0
    for i, g in enumerate(groups, start=1):
        held += g
        print(f"  Turn {i:02d} (RC {rc:03d}): Bring {g} needles to E (total held: {held}/{shoulder_sts}), knit 2 rows (wrap first held needle)")
        rc += 2
    print(f"  Finish (RC {rc:03d}): Cancel Hold (set cam lever to N), knit 1–2 rows across all {shoulder_sts} sts, then bind off / scrap off.")
    return 0


def cmd_curve(args: argparse.Namespace) -> int:
    """Compute a smooth armhole or half-neckline curve using quarter-ellipse approximation."""
    sts_per_cm = args.sts_per_10cm / 10.0
    rows_per_cm = args.rows_per_10cm / 10.0
    total_sts = args.sts if args.sts is not None else int(round(args.width_cm * sts_per_cm))
    total_rows = args.rows if args.rows is not None else int(round(args.height_cm * rows_per_cm))

    print(f"Curve shaping (one side): {total_sts} sts over {total_rows} rows")
    # Quarter ellipse: x(y) = W * (1 - sqrt(1 - (1 - y/H)^2)) stepped every 2 rows
    prev_removed = 0
    steps = []
    for r in range(0, total_rows + 1, 2):
        frac = min(1.0, r / max(1, total_rows))
        # At r=0 (base), bind off initial flat base (~30% of width)
        target_removed = int(round(total_sts * (1.0 - math.sqrt(max(0.0, 1.0 - (1.0 - (1.0 - frac) ** 1.6) ** 2)))))
        if r == 0:
            target_removed = max(1, int(round(total_sts * 0.3)))
        delta = max(0, target_removed - prev_removed)
        if delta > 0:
            steps.append((args.start_row + r, delta))
            prev_removed += delta
    if prev_removed < total_sts:
        steps.append((args.start_row + total_rows, total_sts - prev_removed))

    rem_sts = total_sts
    for rc, dec in steps:
        rem_sts -= dec
        verb = "Bind off / hold" if dec > 1 else "Decrease"
        print(f"  RC {rc:03d}: {verb} {dec} st(s) (remaining to shape: {rem_sts})")
    return 0


# ---------------------------------------------------------------------------
# Simple flat sock (single bed). Logic mirrored 1:1 in garment-shaping-calc/sock.js
# ---------------------------------------------------------------------------

# EU shoe size pair -> (foot length cm, ball-of-foot circumference cm), adult averages.
EU_SOCK_SIZES: Dict[str, Tuple[float, float]] = {
    "35-36": (22.5, 20.5),
    "37-38": (24.0, 21.5),
    "39-40": (25.0, 23.0),
    "41-42": (26.5, 24.0),
    "43-44": (28.0, 25.0),
    "45-46": (29.5, 26.0),
}

FOOT_LENGTH_FIT = 0.96  # sock foot is knit ~4 % shorter than the foot (stretches lengthwise)
WASTE_ROWS = 8


def _round_half_up(x: float) -> int:
    """Math.round-compatible rounding (keeps CLI and web app identical)."""
    return int(math.floor(x + 0.5))


def _even_rows(x: float) -> int:
    """Round to an even row count (>= 2) so the carriage always ends on the starting side."""
    return max(2, 2 * _round_half_up(x / 2.0))


def _needle_label(side: str, half: int, idx: int) -> str:
    """Needle name for index `idx` (0 = left edge) within the left or right half of the bed."""
    return f"L{half - idx}" if side == "left" else f"R{idx + 1}"


def _short_row_steps(section: str, rc0: int, side: str, half: int, k: int) -> List[Dict]:
    """Row-by-row short-row heel/toe cup on one half of the needles (carriage starts on the RIGHT)."""
    steps: List[Dict] = []
    held_l = held_r = 0
    rc = rc0
    # Narrowing: hold 1 needle on the side opposite the carriage every row.
    for _ in range(2 * k):
        carriage_right = rc % 2 == 0
        if carriage_right:  # hold at left edge of the half
            needle = _needle_label(side, half, held_l)
            held_l += 1
            edge = "left"
        else:
            needle = _needle_label(side, half, half - 1 - held_r)
            held_r += 1
            edge = "right"
        steps.append({"section": section, "rc": rc, "kind": "hold", "needle": needle, "edge": edge,
                      "dir": "L" if carriage_right else "R", "working": half - held_l - held_r})
        rc += 1
    # Widening: "2 down, 1 up" – return the innermost held needle on the side opposite the carriage.
    for _ in range(2 * k):
        carriage_right = rc % 2 == 0
        if carriage_right:
            held_l -= 1
            needle = _needle_label(side, half, held_l)
            partner = _needle_label(side, half, held_l - 1) if held_l > 0 else None
            edge = "left"
        else:
            held_r -= 1
            needle = _needle_label(side, half, half - 1 - held_r)
            partner = _needle_label(side, half, half - held_r) if held_r > 0 else None
            edge = "right"
        steps.append({"section": section, "rc": rc, "kind": "return", "needle": needle, "partner": partner,
                      "edge": edge, "dir": "L" if carriage_right else "R", "working": half - held_l - held_r})
        rc += 1
    return steps


def compute_sock_plan(sts10: float, rows10: float, eu_size: Optional[str] = "39-40",
                      foot_length_cm: Optional[float] = None, foot_circ_cm: Optional[float] = None,
                      ease_pct: float = 13.0, leg_cm: float = 15.0, cuff_cm: float = 3.0,
                      heel_side: str = "left", start_from: str = "cuff", bed_mode: str = "single",
                      cuff_style: str = "fnr") -> Dict:
    """Return the full sock plan: derived numbers + ordered RC step list."""
    if eu_size and eu_size in EU_SOCK_SIZES:
        base_len, base_circ = EU_SOCK_SIZES[eu_size]
    else:
        base_len, base_circ = EU_SOCK_SIZES["39-40"]
    foot_len = foot_length_cm if foot_length_cm else base_len
    foot_circ = foot_circ_cm if foot_circ_cm else base_circ
    bed_mode = "double" if bed_mode == "double" else "single"
    cuff_style = "tubular" if cuff_style == "tubular" else "fnr"
    if start_from == "toe":
        start_from = "toe"
    elif start_from == "tube" and bed_mode == "double":
        start_from = "tube"
    else:
        start_from = "cuff"
    sts_cm = sts10 / 10.0
    rows_cm = rows10 / 10.0

    n = max(24, 4 * _round_half_up(foot_circ * (1 - ease_pct / 100.0) * sts_cm / 4.0))
    half = n // 2
    k = _round_half_up(half / 3.0)
    if half - 2 * k < 4:
        k = (half - 4) // 2
    centre = half - 2 * k
    short_rows = 4 * k
    cup_depth_cm = (2 * k) / rows_cm

    other = "right" if heel_side == "left" else "left"
    toe_side = other

    steps: List[Dict] = []
    rc = 0

    if bed_mode == "double":
        q = half // 2
        db_bed = f"L{q}–R{q}"
        cuff_rows = (
            2 * max(2, _round_half_up(2 * cuff_cm * rows_cm))
            if cuff_style == "tubular"
            else _even_rows(cuff_cm * rows_cm)
        )
        leg_rows = 2 * max(1, _round_half_up(max(1.0, leg_cm - cuff_cm) * rows_cm))
        foot_len_adj = (
            max(1.0, foot_len * FOOT_LENGTH_FIT - cup_depth_cm / 2)
            if start_from == "tube"
            else max(1.0, foot_len * FOOT_LENGTH_FIT - cup_depth_cm - cup_depth_cm / 2)
        )
        foot_rows = 2 * max(1, _round_half_up(foot_len_adj * rows_cm))
        kh_range = f"KH {db_bed}"
        kr_range = f"KR {db_bed}"

        if start_from == "toe":
            steps.append({"section": "cast-on", "rc": rc, "kind": "caston_db_toe", "needles": db_bed, "dir": "R", "working": n})
            steps.append({"section": "toe", "rc": rc, "kind": "holdhalf_db", "needles": kr_range, "bed": "KH", "working": half})
            steps.extend([{**s, "bed": "KH"} for s in _short_row_steps("toe", rc, "left", half, k)])
            rc += short_rows
            steps.append({"section": "foot", "rc": rc, "kind": "releasehalf_db", "needles": kr_range, "working": n})
            steps.append({"section": "foot", "rc": rc, "kind": "knit_db", "rows": foot_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += foot_rows
            steps.append({"section": "heel", "rc": rc, "kind": "holdhalf_db", "needles": kr_range, "bed": "KH", "working": half})
            steps.extend([{**s, "bed": "KH"} for s in _short_row_steps("heel", rc, "left", half, k)])
            rc += short_rows
            steps.append({"section": "leg", "rc": rc, "kind": "releasehalf_db", "needles": kr_range, "working": n})
            steps.append({"section": "leg", "rc": rc, "kind": "knit_db", "rows": leg_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += leg_rows
            if cuff_style == "tubular":
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_db", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "cuff", "rc": rc, "kind": "tophem_db", "needles": db_bed, "working": n})
                steps.append({"section": "finish", "rc": rc, "kind": "graft_start", "needles": f"{kh_range} ↔ {kr_range}", "working": half})
            else:
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_rib", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "cuff", "rc": rc, "kind": "rib_bindoff", "working": n})
                steps.append({"section": "finish", "rc": rc, "kind": "graft_start", "needles": f"{kh_range} ↔ {kr_range}", "working": half})
                steps.append({"section": "finish", "rc": rc, "kind": "seam_cuff", "working": n})
        elif start_from == "tube":
            if cuff_style == "tubular":
                steps.append({"section": "cast-on", "rc": rc, "kind": "caston_db_toe", "needles": db_bed, "dir": "R", "working": n})
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_db", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "cuff", "rc": rc, "kind": "hem_db", "needles": db_bed, "working": n})
            else:
                steps.append({"section": "cast-on", "rc": rc, "kind": "caston_db", "needles": db_bed, "dir": "R", "working": n})
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_rib", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "leg", "rc": rc, "kind": "tubular_start", "needles": db_bed, "working": n})
            steps.append({"section": "leg", "rc": rc, "kind": "knit_db", "rows": leg_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += leg_rows
            steps.append({"section": "heel", "rc": rc, "kind": "lifeline", "needles": kh_range, "dir": "L", "working": half})
            rc += 2
            steps.append({"section": "foot", "rc": rc, "kind": "knit_db", "rows": foot_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += foot_rows
            for i in range(k):
                cur_q = q - (i + 1)
                rem_w = n - 4 * (i + 1)
                steps.append({"section": "toe", "rc": rc, "kind": "dec_toe_db", "needles": f"L{cur_q}–R{cur_q}",
                              "rows": 4, "dir": "RL", "working": rem_w})
                rc += 4
            tip_q = q - k
            tip_range = f"L{tip_q}–R{tip_q}"
            tip_working = n - 4 * k
            steps.append({"section": "finish", "rc": rc, "kind": "waste_db", "rows": WASTE_ROWS, "dir": "RL", "working": tip_working})
            steps.append({"section": "finish", "rc": rc, "kind": "graft", "needles": f"KH {tip_range} ↔ KR {tip_range}", "working": tip_working // 2})
            steps.append({"section": "finish", "rc": rc, "kind": "afterthought_heel", "needles": kh_range, "working": half})
            if cuff_style == "fnr":
                steps.append({"section": "finish", "rc": rc, "kind": "seam_cuff", "working": n})
        else:
            if cuff_style == "tubular":
                steps.append({"section": "cast-on", "rc": rc, "kind": "caston_db_toe", "needles": db_bed, "dir": "R", "working": n})
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_db", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "cuff", "rc": rc, "kind": "hem_db", "needles": db_bed, "working": n})
            else:
                steps.append({"section": "cast-on", "rc": rc, "kind": "caston_db", "needles": db_bed, "dir": "R", "working": n})
                steps.append({"section": "cuff", "rc": rc, "kind": "knit_rib", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
                rc += cuff_rows
                steps.append({"section": "leg", "rc": rc, "kind": "tubular_start", "needles": db_bed, "working": n})
            steps.append({"section": "leg", "rc": rc, "kind": "knit_db", "rows": leg_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += leg_rows
            steps.append({"section": "heel", "rc": rc, "kind": "holdhalf_db", "needles": kr_range, "bed": "KH", "working": half})
            steps.extend([{**s, "bed": "KH"} for s in _short_row_steps("heel", rc, "left", half, k)])
            rc += short_rows
            steps.append({"section": "foot", "rc": rc, "kind": "releasehalf_db", "needles": kr_range, "working": n})
            steps.append({"section": "foot", "rc": rc, "kind": "knit_db", "rows": foot_rows, "tension": "T6", "dir": "RL", "working": n})
            rc += foot_rows
            steps.append({"section": "toe", "rc": rc, "kind": "holdhalf_db", "needles": kr_range, "bed": "KH", "working": half})
            steps.extend([{**s, "bed": "KH"} for s in _short_row_steps("toe", rc, "left", half, k)])
            rc += short_rows
            steps.append({"section": "finish", "rc": rc, "kind": "waste_db", "rows": WASTE_ROWS, "dir": "RL", "working": n})
            steps.append({"section": "finish", "rc": rc, "kind": "graft", "needles": f"{kh_range} ↔ {kr_range}", "working": half})
            if cuff_style == "fnr":
                steps.append({"section": "finish", "rc": rc, "kind": "seam_cuff", "working": n})

        warnings: List[str] = []
        if half > KH930_MAX_NEEDLES:
            warnings.append(f"{half} needles/bed exceeds the KH-930 200-needle bed")
        if centre < 6:
            warnings.append(f"Only {centre} centre needles left in heel/toe – consider a finer gauge")

        return {
            "gauge": {"sts10": sts10, "rows10": rows10},
            "footLengthCm": foot_len, "footCircCm": foot_circ, "easePct": ease_pct,
            "legCm": leg_cm, "cuffCm": cuff_cm, "bedMode": bed_mode, "cuffStyle": cuff_style,
            "heelSide": "KH", "toeSide": "KH", "instepSide": "KR",
            "startFrom": start_from,
            "n": n, "half": half, "k": k, "centre": centre,
            "cuffRows": cuff_rows, "legRows": leg_rows, "heelRows": 2 if start_from == "tube" else short_rows,
            "footRows": foot_rows, "toeRows": short_rows, "totalRows": rc,
            "bed": db_bed, "soleRange": kh_range, "instepRange": kr_range,
            "warnings": warnings, "steps": steps,
        }

    cuff_rows = _even_rows(2 * cuff_cm * rows_cm)
    leg_rows = _even_rows(max(1.0, leg_cm - cuff_cm) * rows_cm)
    foot_rows = _even_rows(max(1.0, foot_len * FOOT_LENGTH_FIT - cup_depth_cm - cup_depth_cm / 2) * rows_cm)

    sole_range = f"L{half}–L1" if heel_side == "left" else f"R1–R{half}"
    instep_range = f"R1–R{half}" if heel_side == "left" else f"L{half}–L1"
    bed = f"L{half}–R{half}"

    if start_from == "toe":
        steps.append({"section": "cast-on", "rc": rc, "kind": "caston_all", "needles": bed, "dir": "R", "working": n})
        steps.append({"section": "toe", "rc": rc, "kind": "holdhalf", "needles": sole_range, "working": half})
        steps.extend(_short_row_steps("toe", rc, toe_side, half, k))
        rc += short_rows
        steps.append({"section": "foot", "rc": rc, "kind": "releasehalf", "needles": sole_range, "working": n})
        steps.append({"section": "foot", "rc": rc, "kind": "knit", "rows": foot_rows, "tension": "T6", "dir": "RL", "working": n})
        rc += foot_rows
        steps.append({"section": "heel", "rc": rc, "kind": "holdhalf", "needles": instep_range, "working": half})
        steps.extend(_short_row_steps("heel", rc, heel_side, half, k))
        rc += short_rows
        steps.append({"section": "leg", "rc": rc, "kind": "releasehalf", "needles": instep_range, "working": n})
        steps.append({"section": "leg", "rc": rc, "kind": "knit", "rows": leg_rows, "tension": "T6", "dir": "RL", "working": n})
        rc += leg_rows
        steps.append({"section": "cuff", "rc": rc, "kind": "knit", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": n})
        rc += cuff_rows
        steps.append({"section": "cuff", "rc": rc, "kind": "tophem", "working": n})
        steps.append({"section": "finish", "rc": rc, "kind": "graft_start", "needles": f"{sole_range} ↔ {instep_range}", "working": half})
        steps.append({"section": "finish", "rc": rc, "kind": "seam_simple", "working": n})
    else:
        steps.append({"section": "cast-on", "rc": rc, "kind": "caston", "needles": bed, "dir": "R", "working": half})
        steps.append({"section": "cuff", "rc": rc, "kind": "knit", "rows": cuff_rows, "tension": "T4", "dir": "RL", "working": half})
        rc += cuff_rows
        steps.append({"section": "cuff", "rc": rc, "kind": "hem", "working": n})
        steps.append({"section": "leg", "rc": rc, "kind": "knit", "rows": leg_rows, "tension": "T6", "dir": "RL", "working": n})
        rc += leg_rows
        steps.append({"section": "heel", "rc": rc, "kind": "holdhalf", "needles": instep_range, "working": half})
        steps.extend(_short_row_steps("heel", rc, heel_side, half, k))
        rc += short_rows
        steps.append({"section": "foot", "rc": rc, "kind": "releasehalf", "needles": instep_range, "working": n})
        steps.append({"section": "foot", "rc": rc, "kind": "knit", "rows": foot_rows, "tension": "T6", "dir": "RL", "working": n})
        rc += foot_rows
        steps.append({"section": "toe", "rc": rc, "kind": "holdhalf", "needles": sole_range, "working": half})
        steps.extend(_short_row_steps("toe", rc, toe_side, half, k))
        rc += short_rows
        steps.append({"section": "finish", "rc": rc, "kind": "waste", "rows": WASTE_ROWS, "dir": "RL", "working": n})
        steps.append({"section": "finish", "rc": rc, "kind": "graft", "needles": f"{sole_range} ↔ {instep_range}", "working": half})
        steps.append({"section": "finish", "rc": rc, "kind": "seam", "working": n})

    warnings: List[str] = []
    if n > KH930_MAX_NEEDLES:
        warnings.append(f"{n} needles exceeds the KH-930 200-needle bed")
    if centre < 6:
        warnings.append(f"Only {centre} centre needles left in heel/toe – consider a finer gauge")

    return {
        "gauge": {"sts10": sts10, "rows10": rows10},
        "footLengthCm": foot_len, "footCircCm": foot_circ, "easePct": ease_pct,
        "legCm": leg_cm, "cuffCm": cuff_cm, "bedMode": bed_mode, "cuffStyle": cuff_style,
        "heelSide": heel_side, "toeSide": toe_side, "instepSide": other,
        "startFrom": start_from,
        "n": n, "half": half, "k": k, "centre": centre,
        "cuffRows": cuff_rows, "legRows": leg_rows, "heelRows": short_rows,
        "footRows": foot_rows, "toeRows": short_rows, "totalRows": rc,
        "bed": bed, "soleRange": sole_range, "instepRange": instep_range,
        "warnings": warnings, "steps": steps,
    }


def format_sock_step(s: Dict, plan: Dict) -> str:
    """English action text for one sock step."""
    kind = s["kind"]
    half = plan["half"]
    if kind == "caston":
        return (f"Waste-yarn cast-on over every other needle (1×1) across {s['needles']} "
                f"({half} needles in B), ~8 rows waste yarn + 1 row ravel cord; carriage on the right")
    if kind == "caston_all":
        return (f"Waste-yarn cast-on across all {plan['n']} needles ({s['needles']}), "
                "~8 rows waste yarn + 1 row ravel cord; carriage on the right")
    if kind == "knit":
        if s.get("section") == "cuff":
            return (f"Main yarn, {s['tension']}: knit {s['rows']} rows "
                    "(MARKER: mark 1st cuff row to hang hem later)")
        return f"Main yarn, {s['tension']}: knit {s['rows']} rows"
    if kind == "hem":
        return ("Mock-rib hem (cuff end): bring empty needles to B, hang bars of the marked 1st cuff row onto "
                f"them (fold), mark side edge for seam alignment, set T6 → all {plan['n']} needles in work")
    if kind == "tophem":
        return ("Folded cuff hem (cuff end): hang loops of the marked 1st T4 row onto the needles, "
                "knit 1 loose row (T10) and bind off with the latch tool")
    if kind == "holdhalf":
        return f"Holding cam lever H; push opposite half {s['needles']} to E (they wait)"
    if kind == "releasehalf":
        return f"Push held half {s['needles']} from E back to B → knit on all {plan['n']} needles"
    if kind == "hold":
        arrow = "←" if s.get("dir") == "L" else "→"
        return f"{arrow} Bring {s['needle']} ({s['edge']} edge, opposite carriage) to E, knit 1 row"
    if kind == "return":
        arrow = "←" if s.get("dir") == "L" else "→"
        if s.get("partner"):
            return (f"{arrow} Push {s['needle']} + {s['partner']} to D, knit 1 row, "
                    f"put {s['partner']} back to E (2 down, 1 up)")
        return f"{arrow} Push {s['needle']} to D, knit 1 row"
    if kind == "waste":
        return (f"Push held needles to D, cam lever N; knit {s['rows']} rows waste yarn on all "
                f"{plan['n']} needles and release")
    if kind == "graft":
        return f"Kitchener-graft the toe under the foot: {s['needles']} (fold at the centre)"
    if kind == "graft_start":
        return (f"Remove starting ravel cord/waste yarn and Kitchener-graft the toe under the foot: "
                f"{s['needles']} (fold at the centre)")
    if kind == "seam":
        return "Mattress-stitch the side seam from toe to cuff (align cuff marker); unpick cuff waste yarn; weave in ends"
    if kind == "seam_simple":
        return "Mattress-stitch the side seam from toe to cuff (align cuff marker); weave in ends"
    if kind == "caston_db":
        return (f"Full Needle Rib (FNR) cast-on (KH+KR {s['needles']}, H pitch, {plan['n']} sts total): "
                "zigzag row + 3 circular cast-on rows; carriage on the right")
    if kind == "caston_db_toe":
        return (f"Tubular waste-yarn cast-on (KH+KR {s['needles']}, H pitch, {plan['n']} sts total): "
                "~8 passes waste yarn + ravel cord; carriage on the right")
    if kind == "knit_rib":
        return (f"Full Needle Rib (FNR) cuff ({s['tension']}): knit {s['rows']} passes (flat strip — "
                "MARKER: mark cuff start & end for length reference)")
    if kind == "tubular_start":
        return f"Switch to tubular (circular) knitting on KH+KR ({s['needles']}): KH Left PART + KR Right P.R. (2 passes = 1 round)"
    if kind == "knit_db":
        if s.get("section") == "cuff":
            return (f"Tubular cuff ({s['tension']}): knit {s['rows']} passes ({s['rows'] // 2} rounds) — "
                    "MARKER: mark 1st T4 round (cuff start) to hang hem later")
        return f"Tubular main yarn, {s['tension']}: knit {s['rows']} passes ({s['rows'] // 2} rounds)"
    if kind == "hem_db":
        return (f"Folded tubular hem (cuff end): fold cuff, hang marked 1st T4 round loops onto KH & KR ({s['needles']}), "
                "remove ravel cord/waste yarn; set T6 (seamless)")
    if kind == "tophem_db":
        return (f"Folded tubular hem (cuff end): fold cuff, hang marked 1st T4 round loops onto KH & KR ({s['needles']}), "
                "knit 1 loose round (T10) & latch bind-off (seamless)")
    if kind == "rib_bindoff":
        return "Cuff end: stretchy latch-tool bind-off across all stitches (MARKER: cuff end)"
    if kind == "seam_cuff":
        return f"Mattress-stitch the short FNR cuff side seam (~{plan['cuffCm']} cm); weave in ends"
    if kind == "holdhalf_db":
        other_bed = "KR" if s.get("bed") == "KH" else "KH"
        return f"Set {other_bed} to slip both ways (holds {s['needles']}); set {s.get('bed')} cam to H for short rows"
    if kind == "releasehalf_db":
        return f"Re-engage tubular knitting on KH+KR (cancel H, restore circular cams) → all {plan['n']} sts in work"
    if kind == "lifeline":
        return f"Afterthought heel marker: set KR to slip, knit 2 passes on {s['needles']} with contrasting waste yarn / ravel cord; resume main yarn"
    if kind == "waste_db":
        return f"Cancel H, knit {s['rows']} circular passes waste yarn on KH+KR ({s['working']} sts) and release"
    if kind == "dec_toe_db":
        return (f"Decrease 1 st at both edges of KH & KR (−4 sts → {s['needles']}, empty outer needles to A); "
                f"knit {s['rows']} tubular passes (2 rounds)")
    if kind == "afterthought_heel":
        return (f"Afterthought heel: pick up loops above & below waste-yarn lifeline on {s['needles']}, "
                "remove lifeline, knit short-row heel cup (or decrease in the round & graft)")
    return kind


def cmd_sock(args: argparse.Namespace) -> int:
    plan = compute_sock_plan(args.stitches, args.rows, args.eu_size, args.foot_length_cm, args.foot_circ_cm,
                             args.ease, args.leg_cm, args.cuff_cm, args.heel_side, args.start_from,
                             args.bed_mode, args.cuff_style)
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    md = args.markdown
    head = "| Section | RC | Action | Working sts |\n|---|---:|---|---:|" if md else None
    print(f"Sock: EU {args.eu_size} · foot {plan['footLengthCm']} cm × {plan['footCircCm']} cm · "
          f"ease {plan['easePct']} % · gauge {args.stitches}×{args.rows}/10 cm")
    print(f"N = {plan['n']} sts ({plan['bed']}) · heel/toe on {plan['half']} sts ({plan['soleRange']}): "
          f"hold {plan['k']}/side → {plan['centre']} centre · {plan['heelRows']} short rows each")
    print(f"Rows: cuff {plan['cuffRows']} · leg {plan['legRows']} · heel {plan['heelRows']} · "
          f"foot {plan['footRows']} · toe {plan['toeRows']} · total RC {plan['totalRows']}")
    for w in plan["warnings"]:
        print(f"WARNING: {w}")
    print()
    if head:
        print(head)
    for s in plan["steps"]:
        text = format_sock_step(s, plan)
        if md:
            print(f"| {s['section']} | {s['rc']:03d} | {text} | {s['working']} |")
        else:
            print(f"  [{s['section']:>7}] RC {s['rc']:03d}: {text} -> {s['working']} sts")
    return 0


HEAD_SIZES: dict[str, tuple[float, float, float, float]] = {
    "S": (54.0, 23.0, 9.0, 11.5),
    "M": (57.0, 25.0, 10.0, 12.5),
    "L": (60.0, 26.5, 11.0, 13.5),
}


def _even_sts(x: float, min_val: int = 20) -> int:
    return max(min_val, 2 * _round_half_up(x / 2))


def _hood_bed_range(n: int) -> str:
    h = n // 2
    return f"L{h}–R{h}"


def _compute_hood_side_to_side(
    sts_per_10cm: float,
    rows_per_10cm: float,
    size: str,
    head_circ: float,
    head_height: float,
    neck_cm: float,
    face_height: float,
    ease_pct: float,
    sts_cm: float,
    rows_cm: float,
) -> dict:
    n = _even_sts((neck_cm + head_height) * sts_cm, 40)
    half = n // 2
    bed = _hood_bed_range(n)

    half_depth_cm = (head_circ / 2) * (1 - ease_pct / 100)
    side_rows = _even_rows(half_depth_cm * 0.42 * rows_cm)
    k_crown = max(4, min(n // 3, _round_half_up((half_depth_cm * 0.36 * rows_cm) / 2)))
    crown_wedge_rows = k_crown * 4
    front_rows = _even_rows(max(2.0, half_depth_cm * 0.22) * rows_cm)

    steps: list[dict] = []
    rc = 0

    steps.append({"section": "cast-on", "rc": rc, "kind": "caston_side", "needles": bed, "dir": "R", "working": n})
    steps.append({"section": "side-1", "rc": rc, "kind": "plain", "rows": side_rows, "needles": bed, "dir": "LR", "working": n})
    rc += side_rows

    for i in range(1, k_crown + 1):
        held_r = half - i + 1
        steps.append({
            "section": "crown-1", "rc": rc, "kind": "hold_crown",
            "needle": f"R{held_r}", "edge": "right", "dir": "LR", "working": n - i,
        })
        rc += 2
    for i in range(k_crown - 1, -1, -1):
        ret_r = half - i
        steps.append({
            "section": "crown-1", "rc": rc, "kind": "return_crown",
            "needle": f"R{ret_r}", "edge": "right", "dir": "LR", "working": n - i,
        })
        rc += 2

    steps.append({"section": "face-edge", "rc": rc, "kind": "face_front", "rows": front_rows, "needles": bed, "dir": "LR", "working": n})
    rc += front_rows

    for i in range(1, k_crown + 1):
        held_r = half - i + 1
        steps.append({
            "section": "crown-2", "rc": rc, "kind": "hold_crown",
            "needle": f"R{held_r}", "edge": "right", "dir": "LR", "working": n - i,
        })
        rc += 2
    for i in range(k_crown - 1, -1, -1):
        ret_r = half - i
        steps.append({
            "section": "crown-2", "rc": rc, "kind": "return_crown",
            "needle": f"R{ret_r}", "edge": "right", "dir": "LR", "working": n - i,
        })
        rc += 2

    steps.append({"section": "side-2", "rc": rc, "kind": "plain", "rows": side_rows, "needles": bed, "dir": "LR", "working": n})
    rc += side_rows

    steps.append({"section": "finish", "rc": rc, "kind": "waste_seam", "rows": WASTE_ROWS, "needles": bed, "dir": "LR", "working": n})

    warnings: list[str] = []
    if n > KH930_MAX_NEEDLES:
        warnings.append(f"Requires {n} needles (exceeds KH-930 {KH930_MAX_NEEDLES}-needle bed).")

    return {
        "method": "side-to-side",
        "size": size,
        "headCircCm": head_circ,
        "headHeightCm": head_height,
        "neckCm": neck_cm,
        "faceHeightCm": face_height,
        "easePct": ease_pct,
        "stsPer10cm": sts_per_10cm,
        "rowsPer10cm": rows_per_10cm,
        "n": n,
        "half": half,
        "bed": bed,
        "kCrown": k_crown,
        "sideRows": side_rows,
        "crownWedgeRows": crown_wedge_rows,
        "frontRows": front_rows,
        "totalRows": rc,
        "maxSts": n,
        "warnings": warnings,
        "steps": steps,
    }


def _compute_hood_face_to_back(
    sts_per_10cm: float,
    rows_per_10cm: float,
    size: str,
    head_circ: float,
    head_height: float,
    neck_cm: float,
    face_height: float,
    ease_pct: float,
    sts_cm: float,
    rows_cm: float,
) -> dict:
    n = _even_sts((face_height * 2 + head_circ * 0.32) * (1 - ease_pct / 100) * sts_cm, 48)
    half = n // 2
    bed = _hood_bed_range(n)

    hem_rows = _even_rows(2.5 * rows_cm)
    back_rows = _even_rows(head_circ * 0.24 * rows_cm)
    k_crown = max(4, min(n // 3, _round_half_up(n / 6)))
    crown_rows = k_crown * 4
    centre = n - 2 * k_crown
    neck_rows = _even_rows(neck_cm * rows_cm)

    steps: list[dict] = []
    rc = 0

    steps.append({"section": "cast-on", "rc": rc, "kind": "caston_face", "needles": bed, "dir": "R", "working": n})
    steps.append({"section": "face-hem", "rc": rc, "kind": "face_hem", "rows": hem_rows, "needles": bed, "dir": "LR", "working": n})
    rc += hem_rows
    steps.append({"section": "face-hem", "rc": rc, "kind": "hang_hem", "needles": bed, "dir": "R", "working": n})
    steps.append({"section": "hood-back", "rc": rc, "kind": "plain", "rows": back_rows, "needles": bed, "dir": "LR", "working": n})
    rc += back_rows

    held_l = 0
    held_r = 0
    for _ in range(2 * k_crown):
        carriage_right = rc % 2 == 0
        if carriage_right:
            needle = f"L{half - held_l}"
            held_l += 1
            edge = "left"
        else:
            needle = f"R{half - held_r}"
            held_r += 1
            edge = "right"
        steps.append({
            "section": "crown-turn", "rc": rc, "kind": "hold_turn", "needle": needle, "edge": edge,
            "dir": "L" if carriage_right else "R", "working": n - held_l - held_r,
        })
        rc += 1
    for _ in range(2 * k_crown):
        carriage_right = rc % 2 == 0
        if carriage_right:
            held_l -= 1
            needle = f"L{half - held_l}"
            edge = "left"
        else:
            held_r -= 1
            needle = f"R{half - held_r}"
            edge = "right"
        steps.append({
            "section": "crown-turn", "rc": rc, "kind": "return_turn", "needle": needle, "edge": edge,
            "dir": "L" if carriage_right else "R", "working": n - held_l - held_r,
        })
        rc += 1

    steps.append({"section": "neck", "rc": rc, "kind": "plain", "rows": neck_rows, "needles": bed, "dir": "LR", "working": n})
    rc += neck_rows
    steps.append({"section": "finish", "rc": rc, "kind": "waste_neck", "rows": WASTE_ROWS, "needles": bed, "dir": "LR", "working": n})

    warnings: list[str] = []
    if n > KH930_MAX_NEEDLES:
        warnings.append(f"Requires {n} needles (exceeds KH-930 {KH930_MAX_NEEDLES}-needle bed).")

    return {
        "method": "face-to-back",
        "size": size,
        "headCircCm": head_circ,
        "headHeightCm": head_height,
        "neckCm": neck_cm,
        "faceHeightCm": face_height,
        "easePct": ease_pct,
        "stsPer10cm": sts_per_10cm,
        "rowsPer10cm": rows_per_10cm,
        "n": n,
        "half": half,
        "bed": bed,
        "kCrown": k_crown,
        "centre": centre,
        "hemRows": hem_rows,
        "backRows": back_rows,
        "crownRows": crown_rows,
        "neckRows": neck_rows,
        "totalRows": rc,
        "maxSts": n,
        "warnings": warnings,
        "steps": steps,
    }


def _compute_hood_hinged(
    sts_per_10cm: float,
    rows_per_10cm: float,
    size: str,
    head_circ: float,
    head_height: float,
    neck_cm: float,
    face_height: float,
    ease_pct: float,
    sts_cm: float,
    rows_cm: float,
) -> dict:
    n_gaiter = _even_sts(head_circ * (1 - ease_pct / 100) * sts_cm, 40)
    gaiter_bed = _hood_bed_range(n_gaiter)
    hem_rows = _even_rows(2.5 * rows_cm)
    gaiter_rows = _even_rows(neck_cm * rows_cm)

    n_hood = _even_sts(head_height * sts_cm, 40)
    half_hood = n_hood // 2
    hood_bed = _hood_bed_range(n_hood)
    half_depth_cm = (head_circ / 2) * (1 - ease_pct / 100)
    side_rows = _even_rows(half_depth_cm * 0.42 * rows_cm)
    k_crown = max(4, min(n_hood // 3, _round_half_up((half_depth_cm * 0.36 * rows_cm) / 2)))
    crown_wedge_rows = k_crown * 4
    front_rows = _even_rows(max(2.0, half_depth_cm * 0.22) * rows_cm)

    steps: list[dict] = []
    rc = 0

    steps.append({"section": "gaiter", "rc": rc, "kind": "caston_gaiter", "needles": gaiter_bed, "dir": "R", "working": n_gaiter})
    steps.append({"section": "gaiter", "rc": rc, "kind": "face_hem", "rows": hem_rows, "needles": gaiter_bed, "dir": "LR", "working": n_gaiter})
    rc += hem_rows
    steps.append({"section": "gaiter", "rc": rc, "kind": "hang_hem", "needles": gaiter_bed, "dir": "R", "working": n_gaiter})
    steps.append({"section": "gaiter", "rc": rc, "kind": "plain", "rows": gaiter_rows, "needles": gaiter_bed, "dir": "LR", "working": n_gaiter})
    rc += gaiter_rows
    steps.append({"section": "gaiter", "rc": rc, "kind": "waste_gaiter", "rows": WASTE_ROWS, "needles": gaiter_bed, "dir": "LR", "working": n_gaiter})

    h_rc = 0
    steps.append({"section": "hood-cap", "rc": h_rc, "kind": "caston_hood_cap", "needles": hood_bed, "dir": "R", "working": n_hood})
    steps.append({"section": "side-1", "rc": h_rc, "kind": "plain", "rows": side_rows, "needles": hood_bed, "dir": "LR", "working": n_hood})
    h_rc += side_rows

    for i in range(1, k_crown + 1):
        steps.append({
            "section": "crown-1", "rc": h_rc, "kind": "hold_crown",
            "needle": f"R{half_hood - i + 1}", "edge": "right", "dir": "LR", "working": n_hood - i,
        })
        h_rc += 2
    for i in range(k_crown - 1, -1, -1):
        steps.append({
            "section": "crown-1", "rc": h_rc, "kind": "return_crown",
            "needle": f"R{half_hood - i}", "edge": "right", "dir": "LR", "working": n_hood - i,
        })
        h_rc += 2

    steps.append({"section": "face-edge", "rc": h_rc, "kind": "face_front", "rows": front_rows, "needles": hood_bed, "dir": "LR", "working": n_hood})
    h_rc += front_rows

    for i in range(1, k_crown + 1):
        steps.append({
            "section": "crown-2", "rc": h_rc, "kind": "hold_crown",
            "needle": f"R{half_hood - i + 1}", "edge": "right", "dir": "LR", "working": n_hood - i,
        })
        h_rc += 2
    for i in range(k_crown - 1, -1, -1):
        steps.append({
            "section": "crown-2", "rc": h_rc, "kind": "return_crown",
            "needle": f"R{half_hood - i}", "edge": "right", "dir": "LR", "working": n_hood - i,
        })
        h_rc += 2

    steps.append({"section": "side-2", "rc": h_rc, "kind": "plain", "rows": side_rows, "needles": hood_bed, "dir": "LR", "working": n_hood})
    h_rc += side_rows
    steps.append({"section": "finish", "rc": h_rc, "kind": "waste_hinged", "rows": WASTE_ROWS, "needles": hood_bed, "dir": "LR", "working": n_hood})

    max_sts = max(n_gaiter, n_hood)
    warnings: list[str] = []
    if max_sts > KH930_MAX_NEEDLES:
        warnings.append(f"Requires {max_sts} needles (exceeds KH-930 {KH930_MAX_NEEDLES}-needle bed).")

    return {
        "method": "hinged",
        "size": size,
        "headCircCm": head_circ,
        "headHeightCm": head_height,
        "neckCm": neck_cm,
        "faceHeightCm": face_height,
        "easePct": ease_pct,
        "stsPer10cm": sts_per_10cm,
        "rowsPer10cm": rows_per_10cm,
        "n": n_hood,
        "nGaiter": n_gaiter,
        "gaiterBed": gaiter_bed,
        "bed": hood_bed,
        "hemRows": hem_rows,
        "gaiterRows": gaiter_rows,
        "kCrown": k_crown,
        "sideRows": side_rows,
        "crownWedgeRows": crown_wedge_rows,
        "frontRows": front_rows,
        "gaiterTotalRows": rc,
        "hoodTotalRows": h_rc,
        "totalRows": rc + h_rc,
        "maxSts": max_sts,
        "warnings": warnings,
        "steps": steps,
    }


def _compute_hood_three_panel(
    sts_per_10cm: float,
    rows_per_10cm: float,
    size: str,
    head_circ: float,
    head_height: float,
    neck_cm: float,
    face_height: float,
    ease_pct: float,
    sts_cm: float,
    rows_cm: float,
) -> dict:
    strip_w = _even_sts(head_circ * 0.28 * (1 - ease_pct / 100) * sts_cm, 24)
    strip_bed = _hood_bed_range(strip_w)
    strip_rows = _even_rows((head_height * 1.15 + neck_cm * 0.5) * rows_cm)

    side_sts = _even_sts((head_height + neck_cm * 0.6) * sts_cm, 30)
    side_bed = _hood_bed_range(side_sts)
    face_hem_rows = _even_rows(2.0 * rows_cm)
    side_rows = _even_rows(head_circ * 0.30 * (1 - ease_pct / 100) * rows_cm)

    steps: list[dict] = []
    rc = 0

    steps.append({"section": "center-strip", "rc": rc, "kind": "caston_strip", "needles": strip_bed, "dir": "R", "working": strip_w})
    steps.append({"section": "center-strip", "rc": rc, "kind": "plain", "rows": strip_rows, "needles": strip_bed, "dir": "LR", "working": strip_w})
    rc += strip_rows
    steps.append({"section": "center-strip", "rc": rc, "kind": "waste_strip", "rows": WASTE_ROWS, "needles": strip_bed, "dir": "LR", "working": strip_w})

    s_rc = 0
    steps.append({"section": "side-panels", "rc": s_rc, "kind": "caston_cheek", "needles": side_bed, "dir": "R", "working": side_sts})
    steps.append({"section": "side-panels", "rc": s_rc, "kind": "face_hem", "rows": face_hem_rows, "needles": side_bed, "dir": "LR", "working": side_sts})
    s_rc += face_hem_rows
    steps.append({"section": "side-panels", "rc": s_rc, "kind": "hang_hem", "needles": side_bed, "dir": "R", "working": side_sts})
    steps.append({"section": "side-panels", "rc": s_rc, "kind": "plain", "rows": side_rows, "needles": side_bed, "dir": "LR", "working": side_sts})
    s_rc += side_rows
    steps.append({"section": "finish", "rc": s_rc, "kind": "waste_cheek", "rows": WASTE_ROWS, "needles": side_bed, "dir": "LR", "working": side_sts})

    max_sts = max(strip_w, side_sts)
    warnings: list[str] = []
    if max_sts > KH930_MAX_NEEDLES:
        warnings.append(f"Requires {max_sts} needles (exceeds KH-930 {KH930_MAX_NEEDLES}-needle bed).")

    return {
        "method": "three-panel",
        "size": size,
        "headCircCm": head_circ,
        "headHeightCm": head_height,
        "neckCm": neck_cm,
        "faceHeightCm": face_height,
        "easePct": ease_pct,
        "stsPer10cm": sts_per_10cm,
        "rowsPer10cm": rows_per_10cm,
        "n": side_sts,
        "bed": side_bed,
        "stripW": strip_w,
        "stripBed": strip_bed,
        "stripRows": strip_rows,
        "sideSts": side_sts,
        "sideBed": side_bed,
        "faceHemRows": face_hem_rows,
        "sideRows": side_rows,
        "totalRows": strip_rows + (face_hem_rows + side_rows) * 2,
        "maxSts": max_sts,
        "warnings": warnings,
        "steps": steps,
    }


def compute_hood_plan(
    sts_per_10cm: float,
    rows_per_10cm: float,
    size: str = "M",
    head_circ_cm: float | None = None,
    head_height_cm: float | None = None,
    neck_cm: float | None = None,
    face_height_cm: float | None = None,
    ease_pct: float = 5.0,
    method: str = "side-to-side",
) -> dict:
    preset = HEAD_SIZES.get(size, HEAD_SIZES["M"])
    head_circ = head_circ_cm if head_circ_cm else preset[0]
    head_height = head_height_cm if head_height_cm else preset[1]
    neck = neck_cm if neck_cm else preset[2]
    face_height = face_height_cm if face_height_cm else preset[3]
    sts_cm = sts_per_10cm / 10.0
    rows_cm = rows_per_10cm / 10.0
    if method == "face-to-back":
        return _compute_hood_face_to_back(sts_per_10cm, rows_per_10cm, size, head_circ, head_height, neck, face_height, ease_pct, sts_cm, rows_cm)
    if method == "hinged":
        return _compute_hood_hinged(sts_per_10cm, rows_per_10cm, size, head_circ, head_height, neck, face_height, ease_pct, sts_cm, rows_cm)
    if method == "three-panel":
        return _compute_hood_three_panel(sts_per_10cm, rows_per_10cm, size, head_circ, head_height, neck, face_height, ease_pct, sts_cm, rows_cm)
    return _compute_hood_side_to_side(sts_per_10cm, rows_per_10cm, size, head_circ, head_height, neck, face_height, ease_pct, sts_cm, rows_cm)


def format_hood_step(s: dict, plan: dict) -> str:
    k = s["kind"]
    if k == "caston_side":
        return f"Cast on {plan['n']} sts ({s['needles']}, L=neck / R=crown) with waste yarn + ravel cord"
    if k == "caston_face":
        return f"Cast on {s['working']} sts ({s['needles']}) with waste yarn + ravel cord for face opening"
    if k == "face_hem":
        return f"Folded mock-rib hem (T4): knit {s['rows']} passes — MARKER: mark 1st row"
    if k == "hang_hem":
        return f"Fold hem, hang marked 1st-row loops onto {s['needles']}; set main tension"
    if k == "plain":
        return f"Knit {s['rows']} passes plain stockinette ({s['needles']})"
    if k == "hold_crown":
        return f"H cam: push {s['needle']} (crown edge) to E, knit 2 passes & wrap"
    if k == "return_crown":
        return f"H cam: return {s['needle']} to D (crown edge), knit 2 passes"
    if k == "hold_turn":
        return f"H cam: push {s['needle']} ({s['edge']}) to E, knit 1 pass & wrap"
    if k == "return_turn":
        return f"H cam: return {s['needle']} ({s['edge']}) to D, knit 1 pass"
    if k == "face_front":
        return f"Knit {s['rows']} passes across front face opening ({s['needles']})"
    if k == "waste_seam":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove; mattress-stitch center-back seam"
    if k == "waste_neck":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove; seam neck/chin edge"
    if k == "caston_gaiter":
        return f"Piece 1 (Neck gaiter): cast on {s['working']} sts ({s['needles']}) with waste yarn + ravel cord"
    if k == "waste_gaiter":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove; mattress-stitch gaiter back seam"
    if k == "caston_hood_cap":
        return f"Piece 2 (Hood cap, reset RC 000): cast on {s['working']} sts ({s['needles']})"
    if k == "waste_hinged":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove; seam back & attach to gaiter"
    if k == "caston_strip":
        return f"Panel 1 (Center strip): cast on {s['working']} sts ({s['needles']}) with waste yarn"
    if k == "waste_strip":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove center strip"
    if k == "caston_cheek":
        return f"Panels 2 & 3 (Cheeks ×2, reset RC 000): cast on {s['working']} sts ({s['needles']})"
    if k == "waste_cheek":
        return f"Knit {s['rows']} rows waste yarn ({s['needles']}), remove; repeat 2nd cheek, seam to center strip"
    return k


def cmd_hood(args: argparse.Namespace) -> int:
    plan = compute_hood_plan(
        args.stitches, args.rows, args.size,
        args.head_circ_cm, args.head_height_cm, args.neck_cm, args.face_height_cm,
        args.ease, args.method,
    )
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    md = args.markdown
    head = "| Section | RC | Action | Working sts |\n|---|---:|---|---:|" if md else None
    print(f"Hood ({plan['method']}): Size {plan['size']} · head {plan['headCircCm']}×{plan['headHeightCm']} cm · "
          f"neck {plan['neckCm']} cm · ease {plan['easePct']} % · gauge {args.stitches}×{args.rows}/10 cm")
    print(f"N = {plan['n']} sts ({plan['bed']}) · total RC {plan['totalRows']}")
    for w in plan["warnings"]:
        print(f"WARNING: {w}")
    print()
    if head:
        print(head)
    for s in plan["steps"]:
        text = format_hood_step(s, plan)
        if md:
            print(f"| {s['section']} | {s['rc']:03d} | {text} | {s['working']} |")
        else:
            print(f"  [{s['section']:>10}] RC {s['rc']:03d}: {text} -> {s['working']} sts")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Brother KH-930 + KR-850 garment gauge & shaping calculator")
    sub = p.add_subparsers(dest="cmd", required=True)

    pg = sub.add_parser("gauge", help="Calculate gauge metrics from a swatch")
    pg.add_argument("--stitches", type=float, required=True)
    pg.add_argument("--width-cm", type=float, default=10.0)
    pg.add_argument("--rows", type=float, required=True)
    pg.add_argument("--height-cm", type=float, default=10.0)
    pg.set_defaults(func=cmd_gauge)

    pt = sub.add_parser("taper", help="Compute even increase/decrease schedule")
    pt.add_argument("--sts-per-10cm", type=float, required=True)
    pt.add_argument("--rows-per-10cm", type=float, required=True)
    pt.add_argument("--start-sts", type=int)
    pt.add_argument("--end-sts", type=int)
    pt.add_argument("--start-cm", type=float)
    pt.add_argument("--end-cm", type=float)
    pt.add_argument("--total-rows", type=int)
    pt.add_argument("--length-cm", type=float)
    pt.add_argument("--start-row", type=int, default=0)
    pt.add_argument("--both-sides", action="store_true", help="Shape symmetrically on both sides")
    pt.set_defaults(func=cmd_taper)

    ps = sub.add_parser("shoulder", help="Compute Brother short-row holding schedule for sloped shoulder")
    ps.add_argument("--sts-per-10cm", type=float, required=True)
    ps.add_argument("--rows-per-10cm", type=float, required=True)
    ps.add_argument("--sts", type=int)
    ps.add_argument("--width-cm", type=float)
    ps.add_argument("--rows", type=int)
    ps.add_argument("--drop-cm", type=float)
    ps.add_argument("--start-row", type=int, default=0)
    ps.set_defaults(func=cmd_shoulder)

    pc = sub.add_parser("curve", help="Compute curved armhole/neckline shaping schedule (one side)")
    pc.add_argument("--sts-per-10cm", type=float, required=True)
    pc.add_argument("--rows-per-10cm", type=float, required=True)
    pc.add_argument("--sts", type=int)
    pc.add_argument("--width-cm", type=float)
    pc.add_argument("--rows", type=int)
    pc.add_argument("--height-cm", type=float)
    pc.add_argument("--start-row", type=int, default=0)
    pc.set_defaults(func=cmd_curve)

    pk = sub.add_parser("sock", help="Full RC schedule for a simple flat single-bed sock")
    pk.add_argument("--stitches", type=float, required=True, help="Stitches per 10 cm")
    pk.add_argument("--rows", type=float, required=True, help="Rows per 10 cm")
    pk.add_argument("--eu-size", default="39-40", choices=sorted(EU_SOCK_SIZES))
    pk.add_argument("--foot-length-cm", type=float, help="Override foot length")
    pk.add_argument("--foot-circ-cm", type=float, help="Override ball-of-foot circumference")
    pk.add_argument("--ease", type=float, default=13.0, help="Negative ease %% (default 13)")
    pk.add_argument("--leg-cm", type=float, default=15.0, help="Cuff top to heel start, incl. cuff")
    pk.add_argument("--cuff-cm", type=float, default=3.0, help="Folded mock-rib hem height")
    pk.add_argument("--heel-side", choices=["left", "right"], default="left")
    pk.add_argument("--bed-mode", choices=["single", "double"], default="single", help="Single-bed flat or double-bed tubular (KH+KR)")
    pk.add_argument("--cuff-style", choices=["fnr", "tubular"], default="fnr", help="Double-bed cuff style: FNR (sew cuff) or tubular folded (seamless)")
    pk.add_argument("--start-from", choices=["cuff", "toe", "tube"], default="cuff", help="Start from cuff, toe, or tube (double-bed afterthought heel)")
    pk.add_argument("--markdown", action="store_true", help="Print RC schedule as a Markdown table")
    pk.add_argument("--json", action="store_true", help="Print the raw plan as JSON")
    pk.set_defaults(func=cmd_sock)

    ph = sub.add_parser("hood", help="Full RC schedule for a single-bed KH-930 hood / balaclava")
    ph.add_argument("--stitches", type=float, required=True, help="Stitches per 10 cm")
    ph.add_argument("--rows", type=float, required=True, help="Rows per 10 cm")
    ph.add_argument("--size", default="M", choices=sorted(HEAD_SIZES))
    ph.add_argument("--head-circ-cm", type=float, help="Override head circumference (cm)")
    ph.add_argument("--head-height-cm", type=float, help="Override head height (cm)")
    ph.add_argument("--neck-cm", type=float, help="Override neck/collar height (cm)")
    ph.add_argument("--face-height-cm", type=float, help="Override face opening height (cm)")
    ph.add_argument("--ease", type=float, default=5.0, help="Negative ease %% (default 5)")
    ph.add_argument("--method", choices=["side-to-side", "face-to-back", "hinged", "three-panel"], default="side-to-side", help="Construction method")
    ph.add_argument("--markdown", action="store_true", help="Print RC schedule as a Markdown table")
    ph.add_argument("--json", action="store_true", help="Print the raw plan as JSON")
    ph.set_defaults(func=cmd_hood)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
