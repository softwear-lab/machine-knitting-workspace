#!/usr/bin/env python3
"""Brother KH-930 + KR-850 garment gauge and row-by-row shaping calculator.

Supports:
  - gauge:    Compute stitches/cm, rows/cm, and stitch aspect ratio from a swatch.
  - taper:    Distribute increases/decreases evenly across a row span (sleeves, waist, raglan, V-neck).
  - shoulder: Compute Brother short-row holding schedule for sloped shoulders.
  - curve:    Compute stepped bind-off + decrease shaping for armholes or round necklines.
"""

from __future__ import annotations

import argparse
import math
from typing import List, Tuple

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

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
