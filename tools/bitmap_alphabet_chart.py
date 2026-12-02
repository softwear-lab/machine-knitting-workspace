#!/usr/bin/env python3
"""Deterministically segment a 1-bit monochrome alphabet image and typeset word/text stitch charts.

Zero generative AI: every glyph pixel is copied verbatim from the source 1-bit bitmap and
verified bit-for-bit after composition.

Subcommands:
  - list-fonts: List bundled built-in font presets available via --font.
  - inspect: Detect row bands, baselines, and glyph bounding boxes; print ASCII map + JSON metadata.
  - compose: Typeset a word or multi-line text into exact 1-bit PNG(s), numbered stitch charts,
             knitted gauge preview, SVG grid, and KH-930 float analysis.
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

KH930_MAX_NEEDLES = 200
DESCENDER_CHARS = set("fgjpqy,;()[]{}")
SHEET_FILENAMES = ("sheet.pbm", "sheet.png", "sheet.bmp")


def discover_font_roots() -> List[Path]:
    """Return candidate directories where built-in font presets may live."""
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "assets" / "fonts",
        here / "fonts",
        here.parent / ".agents" / "skills" / "bitmap-alphabet-chart" / "assets" / "fonts",
        Path.home() / ".gemini" / "skills" / "bitmap-alphabet-chart" / "assets" / "fonts",
    ]
    roots: List[Path] = []
    seen = set()
    for cand in candidates:
        resolved = cand.resolve()
        if resolved not in seen and resolved.is_dir():
            seen.add(resolved)
            roots.append(resolved)
    return roots


def list_available_fonts() -> Dict[str, Dict]:
    """Discover all valid built-in font presets across font roots."""
    fonts: Dict[str, Dict] = {}
    for root in discover_font_roots():
        for entry in sorted(root.iterdir()):
            if not entry.is_dir():
                continue
            name = entry.name
            if name in fonts:
                continue
            boxes_path = entry / "glyph_boxes.json"
            sheet_path = next((entry / fn for fn in SHEET_FILENAMES if (entry / fn).is_file()), None)
            if sheet_path is None:
                continue
            meta: Dict = {}
            glyph_chars: List[str] = []
            composite_chars: List[str] = []
            if boxes_path.is_file():
                spec = json.loads(boxes_path.read_text(encoding="utf-8"))
                meta = spec.get("_meta", {}) if isinstance(spec.get("_meta"), dict) else {}
                composites = spec.get("_composites", {}) if isinstance(spec.get("_composites"), dict) else {}
                glyph_chars = [k for k in spec.keys() if not k.startswith("_")]
                composite_chars = list(composites.keys())
            fonts[name] = {
                "name": name,
                "sheet_path": str(sheet_path),
                "glyph_boxes_path": str(boxes_path) if boxes_path.is_file() else None,
                "glyph_count": len(glyph_chars),
                "composite_count": len(composite_chars),
                "characters": "".join(glyph_chars),
                "composites": "".join(composite_chars),
                "meta": meta,
            }
    return fonts


def resolve_source_args(args: argparse.Namespace) -> Tuple[Path, Optional[Path]]:
    """Resolve (image_path, glyph_boxes_path) from --font or explicit --image/--glyph-boxes."""
    font_name = getattr(args, "font", None)
    image_arg = getattr(args, "image", None)
    boxes_arg = getattr(args, "glyph_boxes", None)

    if font_name:
        fonts = list_available_fonts()
        if font_name not in fonts:
            avail = ", ".join(sorted(fonts.keys())) or "(none)"
            raise ValueError(f"Unknown built-in font {font_name!r}. Available fonts: {avail}")
        info = fonts[font_name]
        img_path = Path(image_arg) if image_arg else Path(info["sheet_path"])
        boxes_path = Path(boxes_arg) if boxes_arg else (
            Path(info["glyph_boxes_path"]) if info["glyph_boxes_path"] else None
        )
        return img_path, boxes_path

    if not image_arg:
        raise ValueError("Provide either --image <path> or --font <preset_name> (see `list-fonts`).")
    return Path(image_arg), (Path(boxes_arg) if boxes_arg else None)


def load_binary_source(
    path: Path, threshold: int = 128, invert_source: Optional[bool] = None
) -> Tuple[np.ndarray, bool]:
    """Load an image as a boolean foreground mask (True = foreground glyph pixel).

    If invert_source is None, automatically selects the minority polarity (<50% pixels)
    so both black-on-white and white-on-black 1-bit sheets work out of the box.
    """
    im = Image.open(path)
    gray = np.array(im.convert("L"))
    dark = gray < threshold
    if invert_source is None:
        # Minority pixels are assumed to be glyph strokes
        if dark.sum() > (~dark).sum():
            return ~dark, True
        return dark, False
    return (~dark if invert_source else dark), bool(invert_source)


def find_true_spans(mask_1d: np.ndarray, min_gap: int = 1) -> List[Tuple[int, int]]:
    """Find inclusive [start, end] spans of True values, merging gaps smaller than min_gap."""
    raw: List[Tuple[int, int]] = []
    in_span = False
    start = 0
    for i, val in enumerate(mask_1d):
        if val and not in_span:
            in_span = True
            start = i
        elif not val and in_span:
            in_span = False
            raw.append((start, i - 1))
    if in_span:
        raw.append((start, len(mask_1d) - 1))

    if not raw or min_gap <= 1:
        return raw

    merged: List[Tuple[int, int]] = [raw[0]]
    for s, e in raw[1:]:
        prev_s, prev_e = merged[-1]
        if s - prev_e - 1 < min_gap:
            merged[-1] = (prev_s, e)
        else:
            merged.append((s, e))
    return merged


def detect_row_bands(fg: np.ndarray, min_band_gap: int = 2) -> List[Tuple[int, int]]:
    """Detect horizontal row bands of glyphs separated by at least min_band_gap empty rows."""
    row_has = fg.any(axis=1)
    bands = find_true_spans(row_has, min_gap=min_band_gap)
    if len(bands) == 1 and min_band_gap > 1:
        # Fallback to 1-row gap if sheet is tightly packed
        tight = find_true_spans(row_has, min_gap=1)
        if len(tight) > 1:
            return tight
    return bands


def segment_band_glyphs(
    fg: np.ndarray, y0: int, y1: int, min_col_gap: int = 1
) -> List[Dict]:
    """Segment a horizontal band [y0..y1] into individual glyph bounding boxes."""
    band = fg[y0 : y1 + 1, :]
    col_has = band.any(axis=0)
    col_spans = find_true_spans(col_has, min_gap=min_col_gap)
    items: List[Dict] = []
    for x0, x1 in col_spans:
        sub = band[:, x0 : x1 + 1]
        ys = np.where(sub.any(axis=1))[0]
        ry0, ry1 = y0 + int(ys[0]), y0 + int(ys[-1])
        items.append(
            {
                "x0": int(x0),
                "y0": int(ry0),
                "x1": int(x1),
                "y1": int(ry1),
                "w": int(x1 - x0 + 1),
                "h": int(ry1 - ry0 + 1),
            }
        )
    return items


def estimate_baseline(
    items: Sequence[Dict], labels: Optional[str] = None
) -> int:
    """Estimate the baseline y-coordinate for a row band.

    Uses the modal bottom y-coordinate among non-descender glyphs (if labels are known)
    or across all glyphs in the band.
    """
    if not items:
        return 0
    if labels and len(labels) == len(items):
        non_desc = [
            it["y1"] for ch, it in zip(labels, items) if ch not in DESCENDER_CHARS
        ]
        if non_desc:
            counts = Counter(non_desc)
            # Break ties by preferring the higher frequency, then smaller y (higher line)
            return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    counts = Counter(it["y1"] for it in items)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def parse_row_labels(rows_arg: Optional[str], bands_items: List[List[Dict]]) -> List[str]:
    """Resolve character labels for each row band."""
    if rows_arg:
        row_strs = [r for r in rows_arg.split(",")]
        if len(row_strs) != len(bands_items):
            raise ValueError(
                f"--rows has {len(row_strs)} row(s), but {len(bands_items)} row band(s) were detected. "
                f"Detected glyph counts per band: {[len(b) for b in bands_items]}"
            )
        for idx, (lbls, items) in enumerate(zip(row_strs, bands_items)):
            if len(lbls) != len(items):
                raise ValueError(
                    f"Row {idx + 1}: label string '{lbls}' has {len(lbls)} char(s), "
                    f"but {len(items)} glyph span(s) were detected."
                )
        return row_strs

    total = sum(len(b) for b in bands_items)
    if total == 26:
        alpha = "abcdefghijklmnopqrstuvwxyz"
        out: List[str] = []
        pos = 0
        for b in bands_items:
            out.append(alpha[pos : pos + len(b)])
            pos += len(b)
        return out
    if total == 36:
        alnum = "abcdefghijklmnopqrstuvwxyz0123456789"
        out = []
        pos = 0
        for b in bands_items:
            out.append(alnum[pos : pos + len(b)])
            pos += len(b)
        return out
    raise ValueError(
        f"Auto-labeling expects 26 (a-z) or 36 (a-z0-9) total glyphs, but found {total} "
        f"(counts per band: {[len(b) for b in bands_items]}). Pass --rows explicitly."
    )


def build_composite_glyph(
    fg: np.ndarray, base_glyph: Dict, comp_spec: Dict
) -> Dict:
    """Build a composite glyph (e.g., diacritic like 'ż') from a base glyph and overlay pixels."""
    overlays = comp_spec.get("overlays", [])
    base_bmp = base_glyph["bmp"]
    bh, bw = base_bmp.shape
    base_top = base_glyph["top_rel"]
    base_bot = base_glyph["bot_rel"]

    min_x = 0
    max_x = bw - 1
    min_y = base_top
    max_y = base_bot
    for ov in overlays:
        dx = int(ov["dx"])
        y_rel = int(ov["y_rel"])
        min_x = min(min_x, dx)
        max_x = max(max_x, dx)
        min_y = min(min_y, y_rel)
        max_y = max(max_y, y_rel)

    out_w = max_x - min_x + 1
    out_h = max_y - min_y + 1
    bmp = np.zeros((out_h, out_w), dtype=bool)
    base_x_off = -min_x
    base_y_off = base_top - min_y
    bmp[base_y_off : base_y_off + bh, base_x_off : base_x_off + bw] = base_bmp

    resolved_overlays: List[Dict] = []
    for ov in overlays:
        dx = int(ov["dx"])
        y_rel = int(ov["y_rel"])
        sx, sy = int(ov["src_pixel"][0]), int(ov["src_pixel"][1])
        val = bool(fg[sy, sx])
        if not val:
            raise ValueError(f"Overlay src_pixel ({sx}, {sy}) is not foreground in source bitmap.")
        bmp[y_rel - min_y, dx - min_x] = val
        resolved_overlays.append(
            {"local_x": dx - min_x, "local_y": y_rel - min_y, "src_pixel": (sx, sy)}
        )

    return {
        "bmp": bmp,
        "top_rel": min_y,
        "bot_rel": max_y,
        "w": out_w,
        "h": out_h,
        "src_box": base_glyph["src_box"],
        "baseline": base_glyph["baseline"],
        "composite": {
            "base": comp_spec["base"],
            "base_x_off": base_x_off,
            "base_y_off": base_y_off,
            "base_w": bw,
            "base_h": bh,
            "overlays": resolved_overlays,
        },
    }


def build_glyph_map(
    fg: np.ndarray,
    rows_arg: Optional[str] = None,
    baselines_arg: Optional[str] = None,
    min_band_gap: int = 2,
    min_col_gap: int = 1,
    glyph_boxes_path: Optional[Path] = None,
) -> Tuple[Dict[str, Dict], List[Dict]]:
    """Build character -> glyph metadata dictionary from the source bitmap."""
    if glyph_boxes_path is not None:
        spec = json.loads(glyph_boxes_path.read_text(encoding="utf-8"))
        glyphs: Dict[str, Dict] = {}
        for ch, entry in spec.items():
            if ch.startswith("_"):
                continue
            x0, y0, x1, y1 = (int(entry["x0"]), int(entry["y0"]), int(entry["x1"]), int(entry["y1"]))
            baseline = int(entry.get("baseline", y1))
            glyphs[ch] = {
                "bmp": fg[y0 : y1 + 1, x0 : x1 + 1].copy(),
                "top_rel": y0 - baseline,
                "bot_rel": y1 - baseline,
                "w": x1 - x0 + 1,
                "h": y1 - y0 + 1,
                "src_box": (x0, y0, x1, y1),
                "baseline": baseline,
            }
        composites = spec.get("_composites", {})
        if isinstance(composites, dict):
            for ch, comp_spec in composites.items():
                base_ch = comp_spec["base"]
                if base_ch not in glyphs:
                    raise KeyError(f"Composite glyph {ch!r} references missing base glyph {base_ch!r}.")
                glyphs[ch] = build_composite_glyph(fg, glyphs[base_ch], comp_spec)
        return glyphs, []

    bands = detect_row_bands(fg, min_band_gap=min_band_gap)
    bands_items = [segment_band_glyphs(fg, y0, y1, min_col_gap=min_col_gap) for (y0, y1) in bands]
    row_labels = parse_row_labels(rows_arg, bands_items)

    explicit_baselines: Optional[List[int]] = None
    if baselines_arg:
        explicit_baselines = [int(v.strip()) for v in baselines_arg.split(",")]
        if len(explicit_baselines) != len(bands):
            raise ValueError(
                f"--baselines has {len(explicit_baselines)} value(s), expected {len(bands)}."
            )

    glyphs = {}
    band_summaries: List[Dict] = []
    for idx, ((y0, y1), items, labels) in enumerate(zip(bands, bands_items, row_labels)):
        baseline = explicit_baselines[idx] if explicit_baselines else estimate_baseline(items, labels)
        gaps = [items[i + 1]["x0"] - items[i]["x1"] - 1 for i in range(len(items) - 1)]
        band_summaries.append(
            {
                "band_index": idx + 1,
                "y_range": [y0, y1],
                "baseline": baseline,
                "labels": labels,
                "glyph_count": len(items),
                "source_gaps": gaps,
            }
        )
        for ch, it in zip(labels, items):
            gx0, gy0, gx1, gy1 = it["x0"], it["y0"], it["x1"], it["y1"]
            glyphs[ch] = {
                "bmp": fg[gy0 : gy1 + 1, gx0 : gx1 + 1].copy(),
                "top_rel": gy0 - baseline,
                "bot_rel": gy1 - baseline,
                "w": it["w"],
                "h": it["h"],
                "src_box": (gx0, gy0, gx1, gy1),
                "baseline": baseline,
            }
    return glyphs, band_summaries


def can_place_safely(
    g1: Dict, g2: Dict, dx: int, min_row_gap: int = 1, avoid_diag: bool = True
) -> bool:
    """Check whether placing g2 at horizontal offset dx from g1's left edge keeps clean separation.

    Checks:
      1. Zero pixel overlap.
      2. On every shared row, foreground pixels have at least `min_row_gap` blank pixels between them.
      3. If avoid_diag=True, foreground pixels never touch 8-connectedly (no diagonal kissing).
    """
    b1 = g1["bmp"]
    b2 = g2["bmp"]
    ys1, xs1 = np.where(b1)
    ys2, xs2 = np.where(b2)
    abs_y1 = ys1 + g1["top_rel"]
    abs_x1 = xs1
    abs_y2 = ys2 + g2["top_rel"]
    abs_x2 = xs2 + dx

    dy_mat = np.abs(abs_y1[:, None] - abs_y2[None, :])
    dx_mat = np.abs(abs_x1[:, None] - abs_x2[None, :])

    # Same row: must have at least min_row_gap empty cells between pixels (dx >= min_row_gap + 1)
    same_row = dy_mat == 0
    if np.any(same_row & (dx_mat <= min_row_gap)):
        return False

    # Adjacent row: prevent 8-connected diagonal touch (dy == 1 and dx <= 1)
    if avoid_diag:
        adj_row = dy_mat == 1
        if np.any(adj_row & (dx_mat <= 1)):
            return False

    return True


def compute_pair_gap(
    ch1: str,
    ch2: str,
    g1: Dict,
    g2: Dict,
    default_gap: int,
    auto_kern: bool,
    manual_kern: Dict[str, int],
    min_kern_gap: int = 0,
) -> int:
    """Determine horizontal bounding-box gap between two consecutive glyphs."""
    pair = ch1 + ch2
    if pair in manual_kern:
        return manual_kern[pair]
    if not auto_kern:
        return default_gap

    # Try tightening the bounding-box gap down to min_kern_gap while keeping clean visual separation
    best_gap = default_gap
    for candidate_gap in range(default_gap - 1, min_kern_gap - 1, -1):
        dx = g1["w"] + candidate_gap
        if can_place_safely(g1, g2, dx, min_row_gap=max(1, default_gap), avoid_diag=True):
            best_gap = candidate_gap
        else:
            break
    return best_gap


def resolve_char(ch: str, glyphs: Dict[str, Dict]) -> str:
    """Resolve character against available glyph keys (with case fallback if sheet is single-case)."""
    if ch in glyphs:
        return ch
    if ch.lower() in glyphs:
        return ch.lower()
    if ch.upper() in glyphs:
        return ch.upper()
    raise KeyError(
        f"Character {ch!r} is not in the extracted alphabet ({''.join(sorted(glyphs.keys()))})."
    )


def compose_line(
    glyphs: Dict[str, Dict],
    text: str,
    gap: int,
    auto_kern: bool,
    manual_kern: Dict[str, int],
    space_width: int,
) -> Tuple[np.ndarray, int, List[Dict]]:
    """Compose a single line of text into a binary uint8 array, returning (grid, baseline_y, placements)."""
    tokens = list(text)
    non_space = [resolve_char(c, glyphs) for c in tokens if c != " "]
    if not non_space:
        return np.zeros((1, max(1, space_width)), dtype=np.uint8), 0, []

    min_y = min(glyphs[c]["top_rel"] for c in non_space)
    max_y = max(glyphs[c]["bot_rel"] for c in non_space)
    h = max_y - min_y + 1
    baseline_y = -min_y

    cur_x = 0
    prev_ch: Optional[str] = None
    placements: List[Dict] = []

    for tok in tokens:
        if tok == " ":
            cur_x += space_width
            prev_ch = None
            continue
        ch = resolve_char(tok, glyphs)
        g = glyphs[ch]
        if prev_ch is not None:
            pair_gap = compute_pair_gap(
                prev_ch, ch, glyphs[prev_ch], g, gap, auto_kern, manual_kern
            )
            cur_x += pair_gap
        y = g["top_rel"] - min_y
        placement = {
            "char": ch,
            "x": cur_x,
            "y": y,
            "w": g["w"],
            "h": g["h"],
            "src_box": g["src_box"],
        }
        if "composite" in g:
            placement["composite"] = g["composite"]
        placements.append(placement)
        cur_x += g["w"]
        prev_ch = ch

    w = max(1, cur_x)
    canvas = np.zeros((h, w), dtype=np.uint8)
    for p in placements:
        bmp = glyphs[p["char"]]["bmp"].astype(np.uint8)
        region = canvas[p["y"] : p["y"] + p["h"], p["x"] : p["x"] + p["w"]]
        if np.any(region & bmp):
            raise ValueError(f"Glyph overlap detected while placing {p['char']!r} at x={p['x']}.")
        canvas[p["y"] : p["y"] + p["h"], p["x"] : p["x"] + p["w"]] |= bmp

    return canvas, baseline_y, placements


def compose_text(
    glyphs: Dict[str, Dict],
    text: str,
    gap: int = 1,
    auto_kern: bool = True,
    manual_kern: Optional[Dict[str, int]] = None,
    space_width: Optional[int] = None,
    line_gap: int = 3,
    align: str = "center",
    pad_x: int = 0,
    pad_y: int = 0,
    canvas_width: Optional[int] = None,
) -> Tuple[np.ndarray, List[Dict]]:
    """Compose single-line or multi-line text with optional padding and canvas centering."""
    manual_kern = manual_kern or {}
    if space_width is None:
        med_w = int(np.median([g["w"] for g in glyphs.values()]))
        space_width = max(3, int(round(med_w * 0.6)))

    lines = text.splitlines() or [text]
    line_results = [
        compose_line(glyphs, ln, gap, auto_kern, manual_kern, space_width)
        for ln in lines
    ]
    max_line_w = max(arr.shape[1] for arr, _, _ in line_results)
    total_h = sum(arr.shape[0] for arr, _, _ in line_results) + line_gap * (len(line_results) - 1)

    inner_w = max_line_w
    if canvas_width is not None:
        if canvas_width < max_line_w + 2 * pad_x:
            raise ValueError(
                f"--canvas-width {canvas_width} is narrower than text width ({max_line_w}) + 2*pad_x ({2 * pad_x})."
            )
        out_w = canvas_width
        extra_x = out_w - max_line_w
        left_margin = extra_x // 2
    else:
        out_w = max_line_w + 2 * pad_x
        left_margin = pad_x

    out_h = total_h + 2 * pad_y
    canvas = np.zeros((out_h, out_w), dtype=np.uint8)
    all_placements: List[Dict] = []

    cur_y = pad_y
    for line_idx, (arr, _base_y, placements) in enumerate(line_results):
        lh, lw = arr.shape
        if align == "left":
            x_off = left_margin
        elif align == "right":
            x_off = left_margin + (inner_w - lw)
        else:
            x_off = left_margin + (inner_w - lw) // 2

        canvas[cur_y : cur_y + lh, x_off : x_off + lw] = arr
        for p in placements:
            all_placements.append(
                {
                    **p,
                    "line": line_idx + 1,
                    "x": p["x"] + x_off,
                    "y": p["y"] + cur_y,
                }
            )
        cur_y += lh + line_gap

    return canvas, all_placements


def verify_bit_exact(
    src_fg: np.ndarray, out_grid: np.ndarray, placements: Sequence[Dict]
) -> int:
    """Assert that every placed glyph matches the source bitmap 100% bit-for-bit with zero stray pixels."""
    expected_fg = 0
    for p in placements:
        sx0, sy0, sx1, sy1 = p["src_box"]
        src_slice = src_fg[sy0 : sy1 + 1, sx0 : sx1 + 1].astype(np.uint8)
        dst_slice = out_grid[p["y"] : p["y"] + p["h"], p["x"] : p["x"] + p["w"]]
        if "composite" in p:
            comp = p["composite"]
            expected_bmp = np.zeros((p["h"], p["w"]), dtype=np.uint8)
            bx, by = comp["base_x_off"], comp["base_y_off"]
            bw, bh = comp["base_w"], comp["base_h"]
            expected_bmp[by : by + bh, bx : bx + bw] = src_slice
            for ov in comp["overlays"]:
                os_x, os_y = ov["src_pixel"]
                expected_bmp[ov["local_y"], ov["local_x"]] = int(bool(src_fg[os_y, os_x]))
            if not np.array_equal(expected_bmp, dst_slice):
                raise AssertionError(f"Bit-exact verification failed for composite glyph {p['char']!r}!")
            expected_fg += int(expected_bmp.sum())
        else:
            if not np.array_equal(src_slice, dst_slice):
                raise AssertionError(f"Bit-exact verification failed for glyph {p['char']!r}!")
            expected_fg += int(src_slice.sum())
    actual_fg = int(out_grid.sum())
    if actual_fg != expected_fg:
        raise AssertionError(
            f"Foreground pixel count mismatch: expected {expected_fg}, got {actual_fg}."
        )
    return actual_fg


def analyze_floats(grid: np.ndarray) -> Dict:
    """Compute Fair Isle float run stats (bottom-up knit row numbering)."""
    h, w = grid.shape
    max_0 = 0
    max_1 = 0
    long_floats: List[Tuple[int, int, int]] = []
    for y in range(h):
        row = grid[y]
        run_val = int(row[0])
        run_len = 1
        for x in range(1, w):
            v = int(row[x])
            if v == run_val:
                run_len += 1
            else:
                if run_val == 0:
                    max_0 = max(max_0, run_len)
                else:
                    max_1 = max(max_1, run_len)
                if run_len > 5:
                    long_floats.append((h - y, run_val, run_len))
                run_val = v
                run_len = 1
        if run_val == 0:
            max_0 = max(max_0, run_len)
        else:
            max_1 = max(max_1, run_len)
        if run_len > 5:
            long_floats.append((h - y, run_val, run_len))

    return {
        "width": w,
        "height": h,
        "total_stitches": w * h,
        "foreground_stitches": int(grid.sum()),
        "kh930_200_needle_ok": w <= KH930_MAX_NEEDLES,
        "est_1bit_bytes": ((w + 7) // 8) * h,
        "max_bg_float": max_0,
        "max_fg_float": max_1,
        "long_float_count": len(long_floats),
    }


def ascii_safe_label(text: str) -> str:
    """Transliterate non-ASCII characters for Pillow's built-in ASCII bitmap title font."""
    norm = unicodedata.normalize("NFKD", text)
    return norm.encode("ascii", "ignore").decode("ascii") or text.encode("ascii", "replace").decode("ascii")


def save_1bit_png(grid: np.ndarray, out_path: Path, invert_output: bool = False) -> None:
    """Save binary grid (1=black foreground, 0=white background) as strict 1-bit PNG."""
    arr = (1 - grid) if not invert_output else grid
    Image.fromarray((arr * 255).astype(np.uint8), mode="L").convert(
        "1", dither=Image.Dither.NONE
    ).save(out_path)


def save_numbered_chart_png(
    grid: np.ndarray,
    out_path: Path,
    cell_w: int = 16,
    cell_h: int = 16,
    title: str = "",
    invert_output: bool = False,
) -> None:
    """Render a Brother-style numbered stitch chart PNG (bottom-up knit rows, 5/10-stitch guides)."""
    h, w = grid.shape
    ml, mr, mt, mb = 44, 20, 34 if title else 18, 34
    img_w = ml + w * cell_w + mr
    img_h = mt + h * cell_h + mb
    img = Image.new("RGB", (img_w, img_h), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    if title:
        draw.text((ml, 10), ascii_safe_label(title), fill=(30, 30, 30))

    for y in range(h):
        for x in range(w):
            x0 = ml + x * cell_w
            y0 = mt + y * cell_h
            is_dark = bool(grid[y, x]) ^ invert_output
            fill = (18, 18, 18) if is_dark else (255, 255, 255)
            draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=fill, outline=(210, 210, 210))

    for x in range(0, w + 1, 5):
        lx = ml + x * cell_w
        draw.line([(lx, mt), (lx, mt + h * cell_h)], fill=(90, 90, 90), width=2 if x % 10 == 0 else 1)
        if x < w:
            draw.text((lx + 2, mt + h * cell_h + 6), str(x + 1), fill=(50, 50, 50))
    if w % 5 not in (1, 2):
        draw.text((ml + w * cell_w - 14, mt + h * cell_h + 6), str(w), fill=(50, 50, 50))

    for r in range(0, h + 1):
        ly = mt + (h - r) * cell_h
        if r % 5 == 0:
            draw.line([(ml, ly), (ml + w * cell_w, ly)], fill=(90, 90, 90), width=2 if r % 10 == 0 else 1)
        if r > 0 and (r == 1 or r % 5 == 0 or (r == h and h % 5 != 1)):
            draw.text((10, ly + max(1, (cell_h - 11) // 2)), f"R{r:02d}", fill=(50, 50, 50))

    draw.rectangle([ml, mt, ml + w * cell_w, mt + h * cell_h], outline=(40, 40, 40), width=2)
    img.save(out_path)


def save_numbered_chart_svg(
    grid: np.ndarray,
    out_path: Path,
    cell_w: float = 12.0,
    cell_h: float = 9.0,
    invert_output: bool = False,
) -> None:
    """Export a numbered Brother-style SVG stitch chart (zero external dependencies beyond stdlib)."""
    h, w = grid.shape
    ml, mr, mt, mb = 38.0, 16.0, 16.0, 32.0
    svg_w = ml + w * cell_w + mr
    svg_h = mt + h * cell_h + mb

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w:.0f}" height="{svg_h:.0f}" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}">',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" fill="#ffffff"/>',
    ]
    for y in range(h):
        for x in range(w):
            is_dark = bool(grid[y, x]) ^ invert_output
            fill = "#111111" if is_dark else "#ffffff"
            lines.append(
                f'  <rect x="{ml + x * cell_w:.1f}" y="{mt + y * cell_h:.1f}" '
                f'width="{cell_w:.1f}" height="{cell_h:.1f}" fill="{fill}" stroke="#cccccc" stroke-width="0.5"/>'
            )
    for x in range(0, w + 1, 5):
        lx = ml + x * cell_w
        sw = 1.4 if x % 10 == 0 else 0.9
        lines.append(
            f'  <line x1="{lx:.1f}" y1="{mt:.1f}" x2="{lx:.1f}" y2="{mt + h * cell_h:.1f}" stroke="#666666" stroke-width="{sw}"/>'
        )
        if x < w:
            lines.append(
                f'  <text x="{lx + 2:.1f}" y="{mt + h * cell_h + 14:.1f}" font-family="monospace" font-size="9" fill="#333333">{x + 1}</text>'
            )
    for r in range(0, h + 1, 5):
        ly = mt + (h - r) * cell_h
        sw = 1.4 if r % 10 == 0 else 0.9
        lines.append(
            f'  <line x1="{ml:.1f}" y1="{ly:.1f}" x2="{ml + w * cell_w:.1f}" y2="{ly:.1f}" stroke="#666666" stroke-width="{sw}"/>'
        )
        if r > 0:
            lines.append(
                f'  <text x="6" y="{ly + cell_h * 0.75:.1f}" font-family="monospace" font-size="9" fill="#333333">R{r:02d}</text>'
            )
    lines.append(
        f'  <rect x="{ml:.1f}" y="{mt:.1f}" width="{w * cell_w:.1f}" height="{h * cell_h:.1f}" fill="none" stroke="#222222" stroke-width="1.5"/>'
    )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def format_ascii_map(grid: np.ndarray) -> str:
    """Format a bottom-up numbered ASCII binary map."""
    h, w = grid.shape
    lines = [
        "     " + "".join(str((c + 1) // 10) if (c + 1) % 10 == 0 else " " for c in range(w)),
        "     " + "".join(str((c + 1) % 10) for c in range(w)),
    ]
    for y in range(h):
        r = h - y
        lines.append(f"R{r:02d}: " + "".join("#" if grid[y, x] else "." for x in range(w)))
    return "\n".join(lines)


def parse_kern_arg(kern_arg: Optional[str]) -> Dict[str, int]:
    """Parse manual kerning pairs such as 'fr:0,To:-1'."""
    if not kern_arg:
        return {}
    out: Dict[str, int] = {}
    for item in kern_arg.split(","):
        item = item.strip()
        if not item:
            continue
        pair, val = item.split(":", 1)
        if len(pair) != 2:
            raise ValueError(f"Kerning key must be 2 characters, got {pair!r}.")
        out[pair] = int(val)
    return out


def cmd_list_fonts(_args: argparse.Namespace) -> int:
    fonts = list_available_fonts()
    print(json.dumps({"fonts": list(fonts.values())}, indent=2, ensure_ascii=False))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    src_path, _boxes_path = resolve_source_args(args)
    fg, inverted = load_binary_source(src_path, args.threshold, args.invert_source)
    bands = detect_row_bands(fg, min_band_gap=args.min_band_gap)
    bands_items = [segment_band_glyphs(fg, y0, y1, min_col_gap=args.min_col_gap) for (y0, y1) in bands]

    info = {
        "image": str(src_path),
        "font": args.font,
        "size": [int(fg.shape[1]), int(fg.shape[0])],
        "foreground_pixels": int(fg.sum()),
        "source_inverted": inverted,
        "bands": [],
    }
    for idx, ((y0, y1), items) in enumerate(zip(bands, bands_items), start=1):
        baseline = estimate_baseline(items)
        gaps = [items[i + 1]["x0"] - items[i]["x1"] - 1 for i in range(len(items) - 1)]
        info["bands"].append(
            {
                "band_index": idx,
                "y_range": [y0, y1],
                "estimated_baseline": baseline,
                "glyph_count": len(items),
                "inter_glyph_gaps": gaps,
                "glyphs": items,
            }
        )

    print(json.dumps(info, indent=2))
    if args.ascii:
        print("\n=== Source ASCII Map ===")
        w = fg.shape[1]
        print("    " + "".join(str(c // 10) for c in range(w)))
        print("    " + "".join(str(c % 10) for c in range(w)))
        for r in range(fg.shape[0]):
            print(f"{r:02d}: " + "".join("#" if fg[r, c] else "." for c in range(w)))
    return 0


def cmd_compose(args: argparse.Namespace) -> int:
    src_path, boxes_path = resolve_source_args(args)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fg, inverted = load_binary_source(src_path, args.threshold, args.invert_source)
    glyphs, band_summaries = build_glyph_map(
        fg,
        rows_arg=args.rows,
        baselines_arg=args.baselines,
        min_band_gap=args.min_band_gap,
        min_col_gap=args.min_col_gap,
        glyph_boxes_path=boxes_path,
    )

    manual_kern = parse_kern_arg(args.kern)
    text = args.text.replace("\\n", "\n")
    grid, placements = compose_text(
        glyphs,
        text=text,
        gap=args.gap,
        auto_kern=not args.no_kern,
        manual_kern=manual_kern,
        space_width=args.space_width,
        line_gap=args.line_gap,
        align=args.align,
        pad_x=args.pad_x,
        pad_y=args.pad_y,
        canvas_width=args.canvas_width,
    )

    verified_fg = verify_bit_exact(fg, grid, placements)
    h, w = grid.shape
    raw_stem = args.stem or ascii_safe_label(text.strip())
    stem = "".join(c if c.isalnum() else "_" for c in raw_stem).strip("_") or "word"

    bmp_path = out_dir / f"{stem}_{w}x{h}_1bit.png"
    mir_path = out_dir / f"{stem}_{w}x{h}_1bit_mirrored.png"
    chart_png = out_dir / f"{stem}_{w}x{h}_chart.png"
    gauge_png = out_dir / f"{stem}_{w}x{h}_gauge_chart.png"
    svg_path = out_dir / f"{stem}_{w}x{h}_chart.svg"

    save_1bit_png(grid, bmp_path, invert_output=args.invert_output)
    save_1bit_png(np.fliplr(grid), mir_path, invert_output=args.invert_output)

    display_text = text.replace("\n", " / ")
    save_numbered_chart_png(
        grid,
        chart_png,
        cell_w=16,
        cell_h=16,
        title=f'"{display_text}" Binary Stitch Chart ({w} sts x {h} rows, bottom-up row numbering)',
        invert_output=args.invert_output,
    )
    gauge_cell_h = 14
    gauge_cell_w = max(8, int(round(gauge_cell_h * args.gauge_aspect)))
    save_numbered_chart_png(
        grid,
        gauge_png,
        cell_w=gauge_cell_w,
        cell_h=gauge_cell_h,
        title=f'"{display_text}" Knitted Gauge Preview ({w} sts x {h} rows, ~{args.gauge_aspect:.2f}:1 stitch aspect)',
        invert_output=args.invert_output,
    )
    save_numbered_chart_svg(
        grid,
        svg_path,
        cell_w=round(9.0 * args.gauge_aspect, 1),
        cell_h=9.0,
        invert_output=args.invert_output,
    )

    stats = analyze_floats(grid if not args.invert_output else (1 - grid))
    result = {
        "text": text,
        "font": args.font,
        "source_image": str(src_path),
        "source_inverted": inverted,
        "verified_bit_exact": True,
        "verified_fg_pixels": verified_fg,
        "bands": band_summaries,
        "stats": stats,
        "placements": [
            {
                "char": p["char"],
                "line": p["line"],
                "col_1based": [p["x"] + 1, p["x"] + p["w"]],
                "knit_row_1based": [h - (p["y"] + p["h"] - 1), h - p["y"]],
                "size": [p["w"], p["h"]],
                "src_box": list(p["src_box"]),
            }
            for p in placements
        ],
        "outputs": {
            "1bit_png": str(bmp_path),
            "mirrored_1bit_png": str(mir_path),
            "chart_png": str(chart_png),
            "gauge_chart_png": str(gauge_png),
            "chart_svg": str(svg_path),
        },
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.ascii:
        print("\n=== Verified Binary Map (bottom-up knit rows) ===")
        print(format_ascii_map(grid if not args.invert_output else (1 - grid)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Deterministic 1-bit monochrome alphabet segmenter and word stitch-chart typesetter."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list-fonts", help="List built-in saved alphabet font presets")
    pl.set_defaults(func=cmd_list_fonts)

    pi = sub.add_parser("inspect", help="Inspect alphabet sheet bands, baselines, and glyph spans")
    pi.add_argument("--image", help="Path to 1-bit monochrome alphabet PNG/BMP/PBM")
    pi.add_argument("--font", help="Name of a built-in font preset (see `list-fonts`)")
    pi.add_argument("--threshold", type=int, default=128)
    pi.add_argument("--invert-source", action="store_true", default=None, help="Force light-on-dark source")
    pi.add_argument("--min-band-gap", type=int, default=2, help="Minimum empty rows between alphabet rows")
    pi.add_argument("--min-col-gap", type=int, default=1, help="Minimum empty cols between glyphs")
    pi.add_argument("--ascii", action="store_true", help="Also print source ASCII grid")
    pi.set_defaults(func=cmd_inspect)

    pc = sub.add_parser("compose", help="Typeset a word/phrase into verified 1-bit binary charts")
    pc.add_argument("--image", help="Path to 1-bit monochrome alphabet PNG/BMP/PBM")
    pc.add_argument("--font", help="Name of a built-in font preset (see `list-fonts`)")
    pc.add_argument("--text", required=True, help="Word or multi-line text (use \\n for line breaks)")
    pc.add_argument("--out-dir", required=True, help="Output directory")
    pc.add_argument("--stem", help="Output filename prefix (default: sanitized text)")
    pc.add_argument("--rows", help="Comma-separated row label strings (e.g. 'abcdefghi,jklmnopqr,stuvwxyz')")
    pc.add_argument("--baselines", help="Comma-separated baseline y-coordinates per row band")
    pc.add_argument("--glyph-boxes", help="Optional JSON file mapping char -> {x0,y0,x1,y1,baseline}")
    pc.add_argument("--threshold", type=int, default=128)
    pc.add_argument("--invert-source", action="store_true", default=None, help="Force light-on-dark source")
    pc.add_argument("--invert-output", action="store_true", help="Invert foreground/background in outputs")
    pc.add_argument("--min-band-gap", type=int, default=2)
    pc.add_argument("--min-col-gap", type=int, default=1)
    pc.add_argument("--gap", type=int, default=1, help="Default inter-letter gap in stitches (default: 1)")
    pc.add_argument("--no-kern", action="store_true", help="Disable automatic safe optical kerning")
    pc.add_argument("--kern", help="Manual kerning pair overrides, e.g. 'fr:0,To:-1'")
    pc.add_argument("--space-width", type=int, help="Word space width in stitches")
    pc.add_argument("--line-gap", type=int, default=3, help="Empty rows between lines for multi-line text")
    pc.add_argument("--align", choices=["left", "center", "right"], default="center")
    pc.add_argument("--pad-x", type=int, default=0, help="Horizontal margin stitches on each side")
    pc.add_argument("--pad-y", type=int, default=0, help="Vertical margin rows on top and bottom")
    pc.add_argument("--canvas-width", type=int, help="Optional exact output stitch width (centers text)")
    pc.add_argument("--gauge-aspect", type=float, default=1.35, help="Knitted stitch width/height ratio")
    pc.add_argument("--ascii", action="store_true", help="Print bottom-up ASCII binary map")
    pc.set_defaults(func=cmd_compose)

    return p


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
