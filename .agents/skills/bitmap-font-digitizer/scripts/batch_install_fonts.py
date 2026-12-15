#!/usr/bin/env python3
"""Deterministic, validated, idempotent batch installer for bitmap font presets.

Reads one or more staging manifests (staging_manifest.json), atomically validates
every staged preset (1-bit PBM mode, <50% foreground ratio, _meta schema, inclusive
glyph bounds, non-empty bitmaps, composite src_pixel truth, bit-exact compose_text
+ verify_bit_exact via bitmap_alphabet_chart.py, unique preset IDs, and target file
anchors) before modifying any file.

In normal mode (without --dry-run), installs presets into both repositories:
  1. <workspace_repo>/tools/fonts/<preset_id>/{sheet.pbm,glyph_boxes.json,preview.png}
  2. <app_repo>/previews/<preset_id>.png
  3. <app_repo>/fonts-data.js (preserving exact line-1 comment header & key order)
  4. <app_repo>/index.html (.font-card buttons)
  5. <app_repo>/README.md (total count, contiguous table, specimens, Font Sources)
  6. <workspace_repo>/.agents/skills/bitmap-alphabet-chart/SKILL.md
  7. Optional --progress-json tracker (preserving #1-#4, #6-#12, resolving deferred)

Never modifies tools/sync_tokens.py. Emits a clean JSON summary to stdout.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

DEFAULT_WS_REPO = Path("/home/antigravity/softwear-lab/machine-knitting-workspace")
DEFAULT_APP_REPO = Path("/home/antigravity/softwear-lab/bitmap-alphabet-chart")

DEFAULT_FONTS_JS_HEADER = (
    "// Auto-generated bit-exact bitmap alphabet font data from softwear-lab/machine-knitting-workspace\n"
)
FONTS_JS_MARKER = "window.BITMAP_FONTS = "
INDEX_HTML_ANCHOR = '            </div>\n\n            <div class="align-row">'

README_COUNT_RE = re.compile(r"-\s+\*\*\d+\s+bit-exact built-in bitmap fonts\*\*")
README_TABLE_END_RE = re.compile(r"\r?\n(?:[ \t]*\r?\n)*(?=### Script Italic 11)")
README_SOURCES_ANCHOR_RE = re.compile(r"\r?\n(?:[ \t]*\r?\n)*(?=## Font Sources & License)")
SKILL_LIST_ANCHOR_RE = re.compile(
    r"\r?\n(?:[ \t]*\r?\n)*(?=Run `python3 tools/bitmap_alphabet_chart\.py list-fonts`)"
)

PRESET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
REQUIRED_META_KEYS = (
    "name",
    "description",
    "source_image",
    "sheet_size",
    "source_publication",
    "license",
)
REQUIRED_META_STR_KEYS = (
    "name",
    "description",
    "source_image",
    "source_publication",
    "license",
)
REQUIRED_ADDED_STR_KEYS = (
    "preset",
    "label",
    "card_meta",
    "table_chars",
    "table_metrics",
    "sheet_path",
    "boxes_path",
    "preview_path",
)
URL_RE = re.compile(r"https?://[^\s)\]>]+")
BOLD_PREFIX_RE = re.compile(r"^-\s+\*\*([^*]+)\*\*")


def is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _existing_index_card_pattern(preset_id: str) -> re.Pattern[str]:
    return re.compile(
        rf'(<button type="button" class="font-card(?:\s+active)?" data-font="{re.escape(preset_id)}" aria-pressed="(?:true|false)">\n'
        rf'                <span class="font-card-name">).*?(</span>\n'
        rf'                <span class="font-card-meta">).*?(</span>\n'
        rf'              </button>)',
        re.S,
    )


def load_bac_module(ws_repo: Path) -> Any:
    bac_path = ws_repo / "tools" / "bitmap_alphabet_chart.py"
    if not bac_path.is_file():
        raise FileNotFoundError(f"Missing bitmap_alphabet_chart.py at {bac_path}")
    spec = importlib.util.spec_from_file_location("_bac_batch_installer", str(bac_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not create module spec for {bac_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def resolve_manifest_path(raw: str, manifest_dir: Path) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    return (manifest_dir / p).resolve()


def parse_indices(val: Any, context: str, errors: list[str]) -> list[int]:
    if is_strict_int(val):
        return [int(val)]
    if isinstance(val, list) and val and all(is_strict_int(v) for v in val):
        return [int(v) for v in val]
    errors.append(f"{context}: 'idx' must be an int or non-empty list[int], got {val!r}")
    return []


def parse_files(entry: dict[str, Any], context: str, errors: list[str]) -> list[str]:
    if "files" in entry and entry["files"] is not None:
        val = entry["files"]
        if isinstance(val, list) and val and all(isinstance(v, str) and v.strip() for v in val):
            return [v.strip() for v in val]
        errors.append(f"{context}: 'files' must be a non-empty list[str], got {val!r}")
        return []
    if "file" in entry and entry["file"] is not None:
        val = entry["file"]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        errors.append(f"{context}: 'file' must be a non-empty str, got {val!r}")
        return []
    errors.append(f"{context}: missing required 'file' or 'files'")
    return []


def entry_indices_set(entry: dict[str, Any]) -> set[int]:
    val = entry.get("idx")
    if is_strict_int(val):
        return {int(val)}
    if isinstance(val, list):
        return {int(v) for v in val if is_strict_int(v)}
    return set()


def entry_files_list(entry: dict[str, Any]) -> list[str]:
    if isinstance(entry.get("files"), list):
        return [str(f) for f in entry["files"]]
    if isinstance(entry.get("file"), str):
        return [entry["file"]]
    return []


def format_idx_files(indices: list[int], files: list[str]) -> dict[str, Any]:
    if len(indices) == 1 and len(files) == 1:
        return {"idx": indices[0], "file": files[0]}
    return {"idx": indices, "files": files}


def find_sheet_file(font_dir: Path) -> Path | None:
    for name in ("sheet.pbm", "sheet.png", "sheet.bmp"):
        cand = font_dir / name
        if cand.is_file():
            return cand
    return None


def read_fonts_data_js(fonts_js_path: Path) -> tuple[str, dict[str, Any]]:
    raw_js = fonts_js_path.read_text(encoding="utf-8")
    pos = raw_js.find(FONTS_JS_MARKER)
    if pos == -1:
        raise ValueError(f"Marker {FONTS_JS_MARKER!r} not found in {fonts_js_path}")
    header = raw_js[:pos] or DEFAULT_FONTS_JS_HEADER
    json_str = raw_js[pos + len(FONTS_JS_MARKER) :].strip()
    if json_str.endswith(";"):
        json_str = json_str[:-1].strip()
    db = json.loads(json_str)
    if not isinstance(db, dict):
        raise ValueError(f"Expected JSON object in {fonts_js_path}")
    return header, db


def validate_all(
    manifest_paths: list[Path],
    ws_repo: Path,
    app_repo: Path,
    progress_json_path: Path | None,
) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]], Any | None, dict[str, Any] | None]:
    """Run complete atomic pre-flight validation. Returns (errors, added, skipped, bac, progress_data)."""
    errors: list[str] = []
    validated_added: list[dict[str, Any]] = []
    validated_skipped: list[dict[str, Any]] = []

    # 1. Load bitmap_alphabet_chart.py from ws_repo
    bac = None
    try:
        bac = load_bac_module(ws_repo)
    except Exception as exc:
        errors.append(f"Workspace tool load failed: {exc}")

    # 2. Pre-flight repo anchor checks
    fonts_js_path = app_repo / "fonts-data.js"
    index_html_path = app_repo / "index.html"
    readme_path = app_repo / "README.md"
    skill_path = ws_repo / ".agents" / "skills" / "bitmap-alphabet-chart" / "SKILL.md"

    if not fonts_js_path.is_file():
        errors.append(f"Missing {fonts_js_path}")
    else:
        try:
            read_fonts_data_js(fonts_js_path)
        except Exception as exc:
            errors.append(f"Invalid {fonts_js_path}: {exc}")

    idx_text: str | None = None
    if not index_html_path.is_file():
        errors.append(f"Missing {index_html_path}")
    else:
        idx_text = index_html_path.read_text(encoding="utf-8")
        if INDEX_HTML_ANCHOR not in idx_text:
            errors.append(f"Missing font-selector anchor in {index_html_path}")

    if not readme_path.is_file():
        errors.append(f"Missing {readme_path}")
    else:
        rm_text = readme_path.read_text(encoding="utf-8")
        if README_COUNT_RE.search(rm_text) is None:
            errors.append(f"Missing total font count line in {readme_path}")
        if README_TABLE_END_RE.search(rm_text) is None:
            errors.append(f"Missing '### Script Italic 11' table end anchor in {readme_path}")
        if README_SOURCES_ANCHOR_RE.search(rm_text) is None:
            errors.append(f"Missing '## Font Sources & License' anchor in {readme_path}")

    if not skill_path.is_file():
        errors.append(f"Missing {skill_path}")
    else:
        sk_text = skill_path.read_text(encoding="utf-8")
        if SKILL_LIST_ANCHOR_RE.search(sk_text) is None:
            errors.append(f"Missing list-fonts anchor in {skill_path}")

    # 3. Validate existing progress.json if provided
    progress_data: dict[str, Any] | None = None
    if progress_json_path is not None:
        if progress_json_path.exists() and not progress_json_path.is_file():
            errors.append(f"{progress_json_path}: path exists and is not a regular file")
        elif progress_json_path.is_file():
            try:
                loaded = json.loads(progress_json_path.read_text(encoding="utf-8"))
                if not isinstance(loaded, dict):
                    errors.append(f"{progress_json_path}: top-level JSON must be an object")
                else:
                    progress_lists_ok = True
                    for key in ("added", "skipped", "deferred"):
                        if key in loaded and not isinstance(loaded[key], list):
                            errors.append(f"{progress_json_path}: '{key}' must be a list")
                            progress_lists_ok = False
                    if progress_lists_ok:
                        progress_data = {
                            "added": list(loaded.get("added", [])),
                            "skipped": list(loaded.get("skipped", [])),
                            "deferred": list(loaded.get("deferred", [])),
                        }
                        # Preserve any extra top-level keys if present
                        for k, v in loaded.items():
                            if k not in progress_data:
                                progress_data[k] = v
            except Exception as exc:
                errors.append(f"Failed to read {progress_json_path}: {exc}")
        else:
            progress_data = {"added": [], "skipped": [], "deferred": []}

    # 4. Parse and validate all manifests
    seen_presets: dict[str, str] = {}
    batch_added_indices: set[int] = set()
    batch_skipped_indices: set[int] = set()

    for m_path in manifest_paths:
        if not m_path.is_file():
            errors.append(f"Manifest not found: {m_path}")
            continue
        try:
            manifest = json.loads(m_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Manifest {m_path}: invalid JSON: {exc}")
            continue
        if not isinstance(manifest, dict):
            errors.append(f"Manifest {m_path}: top-level JSON must be an object")
            continue

        added_list = manifest.get("added", [])
        skipped_list = manifest.get("skipped", [])
        if not isinstance(added_list, list):
            errors.append(f"Manifest {m_path}: 'added' must be a list")
            added_list = []
        if not isinstance(skipped_list, list):
            errors.append(f"Manifest {m_path}: 'skipped' must be a list")
            skipped_list = []

        manifest_dir = m_path.parent

        # Validate added entries
        for pos, entry in enumerate(added_list):
            ctx = f"{m_path.name}:added[{pos}]"
            if not isinstance(entry, dict):
                errors.append(f"{ctx}: entry must be an object")
                continue

            entry_err_start = len(errors)

            for req_key in REQUIRED_ADDED_STR_KEYS:
                val = entry.get(req_key)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{ctx}: missing or empty required string field '{req_key}'")

            preset_id = entry.get("preset", "")
            if isinstance(preset_id, str) and preset_id.strip():
                preset_id = preset_id.strip()
                ctx = f"{m_path.name}:added[{pos}]({preset_id})"
                if not PRESET_ID_RE.fullmatch(preset_id):
                    errors.append(
                        f"{ctx}: preset ID {preset_id!r} fails strict regex ^[a-z0-9][a-z0-9-]*$"
                    )
                else:
                    if idx_text is not None and f'data-font="{preset_id}"' in idx_text:
                        if _existing_index_card_pattern(preset_id).search(idx_text) is None:
                            errors.append(
                                f"{ctx}: preset {preset_id!r} already exists in {index_html_path} with unexpected button markup"
                            )
                if preset_id in seen_presets:
                    errors.append(
                        f"{ctx}: duplicate preset ID {preset_id!r} (already seen in {seen_presets[preset_id]})"
                    )
                else:
                    seen_presets[preset_id] = str(m_path)

            # Optional table_pl check
            raw_table_pl = entry.get("table_pl")
            if raw_table_pl is None:
                table_pl = "—"
            elif not isinstance(raw_table_pl, str) or not raw_table_pl.strip():
                errors.append(f"{ctx}: 'table_pl' must be a non-empty string when provided")
                table_pl = "—"
            else:
                table_pl = raw_table_pl.strip()

            # Optional string metadata fields check (type-safe before .strip())
            opt_str_values: dict[str, str] = {}
            for opt_key in ("readme_blurb", "skill_blurb", "book_key", "book_source_bullet"):
                raw_opt = entry.get(opt_key)
                if raw_opt is None:
                    opt_str_values[opt_key] = ""
                elif not isinstance(raw_opt, str):
                    errors.append(
                        f"{ctx}: optional field {opt_key!r} must be a string when provided, got {type(raw_opt).__name__}"
                    )
                    opt_str_values[opt_key] = ""
                else:
                    opt_str_values[opt_key] = raw_opt.strip()

            # Optional or required progress idx/files
            indices: list[int] = []
            files: list[str] = []
            has_idx_or_files = ("idx" in entry) or ("file" in entry) or ("files" in entry)
            if progress_json_path is not None or has_idx_or_files:
                if "idx" in entry:
                    indices = parse_indices(entry["idx"], ctx, errors)
                elif progress_json_path is not None:
                    errors.append(f"{ctx}: 'idx' is required when --progress-json is provided")
                if ("file" in entry) or ("files" in entry):
                    files = parse_files(entry, ctx, errors)
                elif progress_json_path is not None:
                    errors.append(
                        f"{ctx}: 'file' or 'files' is required when --progress-json is provided"
                    )
                batch_added_indices.update(indices)

            # Check gauge_preview_path if provided
            gauge_path: Path | None = None
            raw_gauge = entry.get("gauge_preview_path")
            if raw_gauge is not None:
                if not isinstance(raw_gauge, str):
                    errors.append(
                        f"{ctx}: 'gauge_preview_path' must be a string path when provided, got {type(raw_gauge).__name__}"
                    )
                elif raw_gauge.strip():
                    gauge_path = resolve_manifest_path(raw_gauge.strip(), manifest_dir)
                    if not gauge_path.is_file():
                        errors.append(f"{ctx}: gauge_preview_path not found: {gauge_path}")

            if len(errors) > entry_err_start:
                continue

            sheet_path = resolve_manifest_path(entry["sheet_path"].strip(), manifest_dir)
            boxes_path = resolve_manifest_path(entry["boxes_path"].strip(), manifest_dir)
            preview_path = resolve_manifest_path(entry["preview_path"].strip(), manifest_dir)

            if not sheet_path.is_file():
                errors.append(f"{ctx}: sheet_path not found: {sheet_path}")
            if not boxes_path.is_file():
                errors.append(f"{ctx}: boxes_path not found: {boxes_path}")
            if not preview_path.is_file():
                errors.append(f"{ctx}: preview_path not found: {preview_path}")

            if len(errors) > entry_err_start:
                continue

            # Validate sheet.pbm strictly as 1-bit with 0 < fg_ratio < 0.5
            sheet_w = 0
            sheet_h = 0
            dark: np.ndarray | None = None
            try:
                with Image.open(sheet_path) as im:
                    if im.mode != "1":
                        errors.append(
                            f"{ctx}: sheet {sheet_path} must be strict 1-bit mode '1', got mode {im.mode!r}"
                        )
                    sheet_w, sheet_h = im.size
                    if sheet_w <= 0 or sheet_h <= 0:
                        errors.append(f"{ctx}: invalid sheet dimensions {(sheet_w, sheet_h)}")
                    else:
                        dark = np.array(im.convert("L")) < 128
                        fg_ratio = float(dark.mean())
                        if not (0.0 < fg_ratio < 0.5):
                            errors.append(
                                f"{ctx}: sheet foreground ratio {fg_ratio:.4f} must satisfy 0.0 < fg_ratio < 0.5"
                            )
            except Exception as exc:
                errors.append(f"{ctx}: failed to open sheet {sheet_path}: {exc}")

            # Validate preview.png as a valid PNG
            try:
                with Image.open(preview_path) as pim:
                    if pim.format != "PNG":
                        errors.append(
                            f"{ctx}: preview {preview_path} must be PNG, got format {pim.format!r}"
                        )
                    pim.verify()
            except Exception as exc:
                errors.append(f"{ctx}: invalid preview PNG {preview_path}: {exc}")

            # Validate glyph_boxes.json
            spec: dict[str, Any] | None = None
            try:
                loaded_spec = json.loads(boxes_path.read_text(encoding="utf-8"))
                if not isinstance(loaded_spec, dict):
                    errors.append(f"{ctx}: glyph_boxes.json top-level must be an object")
                else:
                    spec = loaded_spec
            except Exception as exc:
                errors.append(f"{ctx}: failed to parse {boxes_path}: {exc}")

            if spec is not None and dark is not None:
                meta = spec.get("_meta")
                if not isinstance(meta, dict):
                    errors.append(f"{ctx}: glyph_boxes.json missing '_meta' object")
                else:
                    for mk in REQUIRED_META_KEYS:
                        if mk not in meta:
                            errors.append(f"{ctx}: '_meta' missing required key {mk!r}")
                    for mk in REQUIRED_META_STR_KEYS:
                        if mk in meta and (not isinstance(meta[mk], str) or not meta[mk].strip()):
                            errors.append(f"{ctx}: '_meta.{mk}' must be a non-empty string")
                    if "name" in meta and meta["name"] != preset_id:
                        errors.append(
                            f"{ctx}: '_meta.name' ({meta['name']!r}) != manifest preset ({preset_id!r})"
                        )
                    ss = meta.get("sheet_size")
                    if (
                        not isinstance(ss, list)
                        or len(ss) != 2
                        or not all(is_strict_int(v) for v in ss)
                        or ss != [sheet_w, sheet_h]
                    ):
                        errors.append(
                            f"{ctx}: '_meta.sheet_size' ({ss!r}) != actual sheet size {[sheet_w, sheet_h]}"
                        )

                base_chars = [k for k in spec if not k.startswith("_")]
                if not base_chars:
                    errors.append(f"{ctx}: glyph_boxes.json has no base glyph definitions")

                for ch in base_chars:
                    if not isinstance(ch, str) or len(ch) != 1:
                        errors.append(f"{ctx}: base glyph key {ch!r} must be a single character")
                        continue
                    if ch.isspace():
                        errors.append(f"{ctx}: whitespace character {ch!r} is not allowed as glyph key")
                        continue
                    box = spec[ch]
                    if not isinstance(box, dict):
                        errors.append(f"{ctx}: glyph {ch!r} entry must be an object")
                        continue
                    box_ok = True
                    for bk in ("x0", "y0", "x1", "y1", "baseline"):
                        if bk not in box or not is_strict_int(box[bk]):
                            errors.append(
                                f"{ctx}: glyph {ch!r} field {bk!r} must be an int (non-bool)"
                            )
                            box_ok = False
                    if not box_ok:
                        continue
                    x0, y0, x1, y1 = box["x0"], box["y0"], box["x1"], box["y1"]
                    if not (0 <= x0 <= x1 < sheet_w and 0 <= y0 <= y1 < sheet_h):
                        errors.append(
                            f"{ctx}: glyph {ch!r} box ({x0},{y0},{x1},{y1}) out of sheet bounds {sheet_w}x{sheet_h}"
                        )
                        continue
                    if not bool(dark[y0 : y1 + 1, x0 : x1 + 1].any()):
                        errors.append(f"{ctx}: glyph {ch!r} box ({x0},{y0},{x1},{y1}) has zero foreground pixels")

                if "_composites" in spec:
                    composites = spec["_composites"]
                    if not isinstance(composites, dict):
                        errors.append(f"{ctx}: '_composites' must be an object")
                    else:
                        base_set = set(base_chars)
                        for c_ch, comp in composites.items():
                            if not isinstance(c_ch, str) or len(c_ch) != 1:
                                errors.append(
                                    f"{ctx}: composite key {c_ch!r} must be a single character"
                                )
                                continue
                            if c_ch.isspace():
                                errors.append(
                                    f"{ctx}: whitespace composite key {c_ch!r} is not allowed"
                                )
                                continue
                            if not isinstance(comp, dict):
                                errors.append(f"{ctx}: composite {c_ch!r} must be an object")
                                continue
                            base_ch = comp.get("base")
                            if not isinstance(base_ch, str) or base_ch not in base_set:
                                errors.append(
                                    f"{ctx}: composite {c_ch!r} references missing base {base_ch!r}"
                                )
                            overlays = comp.get("overlays")
                            if not isinstance(overlays, list):
                                errors.append(f"{ctx}: composite {c_ch!r} 'overlays' must be a list")
                                continue
                            for ov_i, ov in enumerate(overlays):
                                if not isinstance(ov, dict):
                                    errors.append(
                                        f"{ctx}: composite {c_ch!r} overlay[{ov_i}] must be an object"
                                    )
                                    continue
                                if not is_strict_int(ov.get("dx")) or not is_strict_int(ov.get("y_rel")):
                                    errors.append(
                                        f"{ctx}: composite {c_ch!r} overlay[{ov_i}] requires int dx and y_rel"
                                    )
                                sp = ov.get("src_pixel")
                                if (
                                    not isinstance(sp, (list, tuple))
                                    or len(sp) != 2
                                    or not is_strict_int(sp[0])
                                    or not is_strict_int(sp[1])
                                ):
                                    errors.append(
                                        f"{ctx}: composite {c_ch!r} overlay[{ov_i}] invalid src_pixel {sp!r}"
                                    )
                                    continue
                                sx, sy = int(sp[0]), int(sp[1])
                                if not (0 <= sx < sheet_w and 0 <= sy < sheet_h):
                                    errors.append(
                                        f"{ctx}: composite {c_ch!r} overlay[{ov_i}] src_pixel {(sx, sy)} out of bounds {sheet_w}x{sheet_h}"
                                    )
                                elif not bool(dark[sy, sx]):
                                    errors.append(
                                        f"{ctx}: composite {c_ch!r} overlay[{ov_i}] src_pixel {(sx, sy)} is not foreground"
                                    )

            # Bit-exact verification via bitmap_alphabet_chart.py
            verified_fg = 0
            glyph_count = 0
            if len(errors) == entry_err_start and bac is not None and spec is not None:
                try:
                    fg, inverted = bac.load_binary_source(
                        sheet_path, threshold=128, invert_source=None
                    )
                    if inverted:
                        errors.append(
                            f"{ctx}: load_binary_source auto-inverted {sheet_path} (foreground must be minority)"
                        )
                    else:
                        glyph_map, _ = bac.build_glyph_map(fg, glyph_boxes_path=boxes_path)
                        compose_chars = [ch for ch in glyph_map.keys() if not ch.isspace()]
                        if len(compose_chars) != len(glyph_map) or not compose_chars:
                            errors.append(
                                f"{ctx}: invalid whitespace or empty glyph_map ({len(glyph_map)} glyphs)"
                            )
                        else:
                            lines = [
                                "".join(compose_chars[i : i + 16])
                                for i in range(0, len(compose_chars), 16)
                            ]
                            all_text = "\n".join(lines)
                            grid, placements = bac.compose_text(
                                glyph_map, text=all_text, gap=1, auto_kern=True
                            )
                            if len(placements) != len(compose_chars):
                                errors.append(
                                    f"{ctx}: placement count {len(placements)} != glyph count {len(compose_chars)}"
                                )
                            verified_fg = int(bac.verify_bit_exact(fg, grid, placements))
                            if verified_fg <= 0:
                                errors.append(f"{ctx}: verify_bit_exact returned non-positive fg count {verified_fg}")
                            glyph_count = len(glyph_map)
                except Exception as exc:
                    errors.append(f"{ctx}: bit-exact verification failed: {exc}")

            if len(errors) == entry_err_start and spec is not None:
                meta = spec["_meta"]
                readme_blurb = opt_str_values["readme_blurb"] or meta["description"].strip()
                skill_blurb = opt_str_values["skill_blurb"] or meta["description"].strip()
                validated_added.append(
                    {
                        "preset": preset_id,
                        "label": entry["label"].strip(),
                        "card_meta": entry["card_meta"].strip(),
                        "table_chars": entry["table_chars"].strip(),
                        "table_pl": table_pl,
                        "table_metrics": entry["table_metrics"].strip(),
                        "readme_blurb": readme_blurb,
                        "skill_blurb": skill_blurb,
                        "book_key": opt_str_values["book_key"],
                        "book_source_bullet": opt_str_values["book_source_bullet"],
                        "sheet_path": sheet_path,
                        "boxes_path": boxes_path,
                        "preview_path": preview_path,
                        "gauge_preview_path": gauge_path,
                        "spec": spec,
                        "indices": indices,
                        "files": files,
                        "glyph_count": glyph_count,
                        "verified_fg": verified_fg,
                    }
                )

        # Validate skipped entries
        for pos, entry in enumerate(skipped_list):
            ctx = f"{m_path.name}:skipped[{pos}]"
            if not isinstance(entry, dict):
                errors.append(f"{ctx}: entry must be an object")
                continue
            entry_err_start = len(errors)
            indices = parse_indices(entry.get("idx"), ctx, errors)
            files = parse_files(entry, ctx, errors)
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                errors.append(f"{ctx}: missing or empty 'reason'")
            if len(errors) == entry_err_start:
                batch_skipped_indices.update(indices)
                validated_skipped.append(
                    {
                        "indices": indices,
                        "files": files,
                        "reason": reason.strip(),
                    }
                )

    # 5. Contradiction check: no index in BOTH added and skipped within the batch
    overlap = sorted(batch_added_indices & batch_skipped_indices)
    if overlap:
        errors.append(
            f"Contradictory file index(es) present in both 'added' and 'skipped': {overlap}"
        )

    return errors, validated_added, validated_skipped, bac, progress_data


def install_font_files(
    validated_added: list[dict[str, Any]],
    ws_repo: Path,
    app_repo: Path,
) -> None:
    app_previews_dir = app_repo / "previews"
    app_previews_dir.mkdir(parents=True, exist_ok=True)

    for item in validated_added:
        pid = item["preset"]
        ws_font_dir = ws_repo / "tools" / "fonts" / pid
        ws_font_dir.mkdir(parents=True, exist_ok=True)

        # Copy / save strict 1-bit PBM (PPM format, mode '1')
        dst_sheet = ws_font_dir / "sheet.pbm"
        src_sheet: Path = item["sheet_path"]
        im_copy: Image.Image | None = None
        with Image.open(src_sheet) as im:
            if im.mode != "1":
                raise RuntimeError(f"Expected 1-bit sheet for {pid}, got {im.mode!r}")
            is_true_pbm = src_sheet.suffix.lower() == ".pbm" and im.format == "PPM"
            if not is_true_pbm:
                im.load()
                im_copy = im.copy()
        if is_true_pbm:
            if src_sheet.resolve() != dst_sheet.resolve():
                shutil.copy2(src_sheet, dst_sheet)
        else:
            assert im_copy is not None
            im_copy.save(dst_sheet, format="PPM")
            im_copy.close()
        # Verify written sheet.pbm reloads as strict 1-bit PBM
        with Image.open(dst_sheet) as check_im:
            if check_im.mode != "1" or check_im.format != "PPM":
                raise RuntimeError(
                    f"Written {dst_sheet} did not reload as 1-bit PBM (mode={check_im.mode!r}, format={check_im.format!r})"
                )

        # Write formatted glyph_boxes.json
        dst_boxes = ws_font_dir / "glyph_boxes.json"
        dst_boxes.write_text(
            json.dumps(item["spec"], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        # Copy preview.png into both repos
        src_preview: Path = item["preview_path"]
        dst_ws_preview = ws_font_dir / "preview.png"
        dst_app_preview = app_previews_dir / f"{pid}.png"
        if src_preview.resolve() != dst_ws_preview.resolve():
            shutil.copy2(src_preview, dst_ws_preview)
        if src_preview.resolve() != dst_app_preview.resolve():
            shutil.copy2(src_preview, dst_app_preview)


def compute_ordered_font_ids(
    ws_repo: Path,
    existing_order: list[str],
    manifest_preset_ids: list[str],
    include_manifest_virtually: bool = False,
) -> list[str]:
    fonts_root = ws_repo / "tools" / "fonts"
    disk_valid: set[str] = set()
    if fonts_root.is_dir():
        for sub in fonts_root.iterdir():
            if not sub.is_dir():
                continue
            if (sub / "glyph_boxes.json").is_file() and find_sheet_file(sub) is not None:
                disk_valid.add(sub.name)

    available = set(disk_valid)
    if include_manifest_virtually:
        available.update(manifest_preset_ids)

    ordered: list[str] = []
    seen: set[str] = set()

    for pid in existing_order:
        if pid in available and pid not in seen:
            ordered.append(pid)
            seen.add(pid)

    for pid in manifest_preset_ids:
        if pid in available and pid not in seen:
            ordered.append(pid)
            seen.add(pid)

    for pid in sorted(available):
        if pid not in seen:
            ordered.append(pid)
            seen.add(pid)

    return ordered


def rebuild_fonts_data_js(
    ws_repo: Path,
    app_repo: Path,
    manifest_preset_ids: list[str],
    bac: Any,
) -> int:
    fonts_js_path = app_repo / "fonts-data.js"
    header, existing_db = read_fonts_data_js(fonts_js_path)
    ordered_ids = compute_ordered_font_ids(
        ws_repo, list(existing_db.keys()), manifest_preset_ids, include_manifest_virtually=False
    )

    rebuilt_db: dict[str, Any] = {}
    for pid in ordered_ids:
        font_dir = ws_repo / "tools" / "fonts" / pid
        sheet_file = find_sheet_file(font_dir)
        boxes_file = font_dir / "glyph_boxes.json"
        if sheet_file is None or not boxes_file.is_file():
            raise RuntimeError(f"Incomplete font directory: {font_dir}")
        spec = json.loads(boxes_file.read_text(encoding="utf-8"))
        fg, _ = bac.load_binary_source(sheet_file)
        glyph_map, _ = bac.build_glyph_map(fg, glyph_boxes_path=boxes_file)
        rebuilt_db[pid] = {
            "name": pid,
            "meta": spec.get("_meta", {}),
            "glyphs": {
                ch: {
                    "w": int(g["w"]),
                    "h": int(g["h"]),
                    "topRel": int(g["top_rel"]),
                    "botRel": int(g["bot_rel"]),
                    "rows": ["".join("1" if px else "0" for px in row) for row in g["bmp"]],
                }
                for ch, g in glyph_map.items()
            },
        }

    payload = (
        header
        + FONTS_JS_MARKER
        + json.dumps(rebuilt_db, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    fonts_js_path.write_text(payload, encoding="utf-8")
    return len(rebuilt_db)


def update_index_html_batch(index_path: Path, validated_added: list[dict[str, Any]]) -> None:
    text = index_path.read_text(encoding="utf-8")
    new_cards: list[str] = []

    for item in validated_added:
        pid = item["preset"]
        esc_label = html.escape(item["label"], quote=False)
        esc_meta = html.escape(item["card_meta"], quote=False)
        existing_pat = _existing_index_card_pattern(pid)
        if existing_pat.search(text):
            text = existing_pat.sub(
                lambda m: f"{m.group(1)}{esc_label}{m.group(2)}{esc_meta}{m.group(3)}",
                text,
                count=1,
            )
        elif f'data-font="{pid}"' in text:
            raise RuntimeError(
                f"Preset {pid!r} already exists in {index_path} with unexpected button markup"
            )
        else:
            new_cards.append(
                f'              <button type="button" class="font-card" data-font="{pid}" aria-pressed="false">\n'
                f'                <span class="font-card-name">{esc_label}</span>\n'
                f'                <span class="font-card-meta">{esc_meta}</span>\n'
                f'              </button>\n'
            )

    if new_cards:
        if INDEX_HTML_ANCHOR not in text:
            raise RuntimeError(f"Could not locate font-selector closing anchor in {index_path}")
        text = text.replace(INDEX_HTML_ANCHOR, "".join(new_cards) + INDEX_HTML_ANCHOR, 1)

    index_path.write_text(text, encoding="utf-8")


def _extract_non_cc0_urls(text: str) -> set[str]:
    urls: set[str] = set()
    for raw in URL_RE.findall(text):
        cleaned = raw.rstrip(".,;:")
        if "creativecommons.org/publicdomain/zero/1.0" in cleaned.lower():
            continue
        urls.add(cleaned.lower())
    return urls


def _normalize_ws_lower(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _extract_bold_heading(bullet: str) -> str:
    m = BOLD_PREFIX_RE.match(bullet.strip())
    if not m:
        return ""
    heading = m.group(1)
    # Strip trailing parenthetical preset listing, e.g. "Dillmont font presets (`...`)"
    heading = re.sub(r"\s*\([^)]*\)\s*$", "", heading)
    return _normalize_ws_lower(heading)


def _extract_book_tokens(book_key: str) -> list[str]:
    bk = book_key.strip().lower()
    if not bk:
        return []
    tokens = [bk]
    # Also extract long numeric identifier tokens (e.g., MAB 31962004370163)
    for num in re.findall(r"\d{10,}", bk):
        if num not in tokens:
            tokens.append(num)
    return tokens


def _bullet_matches_existing(book_key: str, bullet: str, existing_bullet: str) -> bool:
    if _normalize_ws_lower(bullet) == _normalize_ws_lower(existing_bullet):
        return True
    cand_urls = _extract_non_cc0_urls(bullet)
    exist_urls = _extract_non_cc0_urls(existing_bullet)
    if cand_urls and (cand_urls & exist_urls):
        return True
    eb_lower = existing_bullet.lower()
    for tok in _extract_book_tokens(book_key):
        if len(tok) >= 4 and tok in eb_lower:
            return True
    cand_heading = _extract_bold_heading(bullet)
    exist_heading = _extract_bold_heading(existing_bullet)
    if cand_heading and exist_heading and cand_heading == exist_heading:
        return True
    return False


def _update_readme_sources_section(text: str, validated_added: list[dict[str, Any]]) -> str:
    sec_hdr = "## Font Sources & License"
    sec_start = text.find(sec_hdr)
    if sec_start == -1:
        raise RuntimeError("Could not locate '## Font Sources & License' in README.md")

    body_start = sec_start + len(sec_hdr)
    next_h2 = re.search(r"\n## ", text[body_start:])
    sec_end = body_start + next_h2.start() if next_h2 else len(text)
    section_text = text[sec_start:sec_end]

    lines = section_text.splitlines(keepends=True)
    existing_book_bullets = [
        ln.strip()
        for ln in lines
        if ln.startswith("- ") and not ln.startswith("- **License**:")
    ]

    # Collect and deduplicate candidate book bullets across the batch and against existing bullets
    to_insert: list[str] = []
    seen_book_keys: set[str] = set()
    for item in validated_added:
        raw_bullet = item.get("book_source_bullet", "").strip()
        if not raw_bullet:
            continue
        bullet = re.sub(r"\s*\r?\n\s*", " ", raw_bullet).strip()
        if not bullet.startswith("- "):
            bullet = "- " + bullet
        book_key = item.get("book_key", "").strip()
        bk_lower = book_key.lower()
        if bk_lower and bk_lower in seen_book_keys:
            continue
        if any(_bullet_matches_existing(book_key, bullet, eb) for eb in existing_book_bullets):
            if bk_lower:
                seen_book_keys.add(bk_lower)
            continue
        if any(_bullet_matches_existing(book_key, bullet, nb) for nb in to_insert):
            if bk_lower:
                seen_book_keys.add(bk_lower)
            continue
        if bk_lower:
            seen_book_keys.add(bk_lower)
        to_insert.append(bullet)

    if not to_insert:
        return text

    insert_lines = [b + "\n" for b in to_insert]

    # Insert immediately before "- **License**:" bullet if present
    license_idx = None
    for i, ln in enumerate(lines):
        if ln.startswith("- **License**:"):
            license_idx = i
            break

    if license_idx is not None:
        new_lines = lines[:license_idx] + insert_lines + lines[license_idx:]
    else:
        # Insert after last non-blank line in section
        insert_pos = len(lines)
        while insert_pos > 0 and lines[insert_pos - 1].strip() == "":
            insert_pos -= 1
        if insert_pos > 0 and not lines[insert_pos - 1].endswith("\n"):
            lines[insert_pos - 1] += "\n"
        new_lines = lines[:insert_pos] + insert_lines + lines[insert_pos:]

    return text[:sec_start] + "".join(new_lines) + text[sec_end:]


def update_readme_batch(
    readme_path: Path,
    validated_added: list[dict[str, Any]],
    total_fonts: int,
) -> None:
    text = readme_path.read_text(encoding="utf-8")

    # 1. Update total font count
    text, count = README_COUNT_RE.subn(
        f"- **{total_fonts} bit-exact built-in bitmap fonts**",
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError(f"Could not locate total font count line in {readme_path}")

    # 2. Update / insert Built-in Bitmap Fonts table rows (strictly contiguous)
    new_rows: list[str] = []
    for item in validated_added:
        pid = item["preset"]
        row = (
            f"| `{pid}` | **{item['label']}** | {item['table_chars']} | "
            f"{item['table_pl']} | {item['table_metrics']} |"
        )
        row_pat = re.compile(rf"^\| `{re.escape(pid)}` \|.*$", re.M)
        if row_pat.search(text):
            text = row_pat.sub(lambda _m, r=row: r, text, count=1)
        else:
            new_rows.append(row + "\n")

    if new_rows:
        m = README_TABLE_END_RE.search(text)
        if m is None:
            raise RuntimeError(f"Could not locate Built-in Bitmap Fonts table end in {readme_path}")
        text = text[: m.start()] + "\n" + "".join(new_rows) + "\n" + text[m.end() :]

    # 3. Update / insert specimen sections (deduplicated by preset_id)
    new_sections: list[str] = []
    for item in validated_added:
        pid = item["preset"]
        section = (
            f"### {item['label']} (`{pid}`)\n"
            f"{item['readme_blurb']}\n\n"
            f"![{item['label']} specimen](previews/{pid}.png)"
        )
        sec_pat = re.compile(
            rf"^### [^\n]*\(`{re.escape(pid)}`\)\r?\n.*?"
            rf"(?=\r?\n(?:[ \t]*\r?\n)*(?:### |## Font Sources & License))",
            re.S | re.M,
        )
        if sec_pat.search(text):
            text = sec_pat.sub(lambda _m, s=section: s, text, count=1)
        else:
            new_sections.append(section)

    if new_sections:
        m_src = README_SOURCES_ANCHOR_RE.search(text)
        if m_src is None:
            raise RuntimeError(f"Could not locate Font Sources & License section in {readme_path}")
        joined = "\n\n".join(new_sections)
        text = text[: m_src.start()] + "\n\n" + joined + "\n\n" + text[m_src.end() :]

    # 4. Update ## Font Sources & License bullets
    text = _update_readme_sources_section(text, validated_added)

    readme_path.write_text(text, encoding="utf-8")


def update_skill_md_batch(skill_path: Path, validated_added: list[dict[str, Any]]) -> None:
    text = skill_path.read_text(encoding="utf-8")
    new_bullets: list[str] = []

    for item in validated_added:
        pid = item["preset"]
        blurb = re.sub(r"\s*\r?\n\s*", " ", item["skill_blurb"]).strip()
        if blurb and blurb[-1] not in ".!?":
            blurb += "."
        bullet = f"- **`{pid}`** (`tools/fonts/{pid}/`): {blurb}"
        pat = re.compile(rf"^- \*\*`{re.escape(pid)}`\*\*.*$", re.M)
        if pat.search(text):
            text = pat.sub(lambda _m, b=bullet: b, text, count=1)
        else:
            new_bullets.append(bullet + "\n")

    if new_bullets:
        m = SKILL_LIST_ANCHOR_RE.search(text)
        if m is None:
            raise RuntimeError(f"Could not locate Saved Built-in Fonts end anchor in {skill_path}")
        text = text[: m.start()] + "\n" + "".join(new_bullets) + "\n" + text[m.end() :]

    skill_path.write_text(text, encoding="utf-8")


def merge_progress_data(
    progress_data: dict[str, Any],
    validated_added: list[dict[str, Any]],
    validated_skipped: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, int]]:
    merged = {k: (list(v) if isinstance(v, list) else v) for k, v in progress_data.items()}
    added_list: list[dict[str, Any]] = list(merged.get("added", []))
    skipped_list: list[dict[str, Any]] = list(merged.get("skipped", []))
    deferred_list: list[dict[str, Any]] = list(merged.get("deferred", []))

    # Deduplicate added by preset ID (supports multiple presets per single plate index!)
    preset_to_pos = {
        e["preset"]: i
        for i, e in enumerate(added_list)
        if isinstance(e, dict) and isinstance(e.get("preset"), str)
    }
    for item in validated_added:
        rec = format_idx_files(item["indices"], item["files"])
        rec["preset"] = item["preset"]
        if item["preset"] in preset_to_pos:
            added_list[preset_to_pos[item["preset"]]] = rec
        else:
            preset_to_pos[item["preset"]] = len(added_list)
            added_list.append(rec)

    # Deduplicate skipped by (sorted indices tuple, files tuple)
    skip_key_to_pos: dict[tuple[tuple[int, ...], tuple[str, ...]], int] = {}
    for i, e in enumerate(skipped_list):
        if isinstance(e, dict):
            key = (tuple(sorted(entry_indices_set(e))), tuple(entry_files_list(e)))
            skip_key_to_pos[key] = i

    for item in validated_skipped:
        rec = format_idx_files(item["indices"], item["files"])
        rec["reason"] = item["reason"]
        key = (tuple(sorted(item["indices"])), tuple(item["files"]))
        if key in skip_key_to_pos:
            skipped_list[skip_key_to_pos[key]] = rec
        else:
            skip_key_to_pos[key] = len(skipped_list)
            skipped_list.append(rec)

    # Resolve deferred entries covered by added or skipped
    added_presets = {
        e["preset"]
        for e in added_list
        if isinstance(e, dict) and isinstance(e.get("preset"), str)
    }
    accounted_indices: set[int] = set()
    for e in added_list + skipped_list:
        if isinstance(e, dict):
            accounted_indices.update(entry_indices_set(e))

    remaining_deferred: list[dict[str, Any]] = []
    for d in deferred_list:
        if not isinstance(d, dict):
            remaining_deferred.append(d)
            continue
        d_preset = d.get("preset")
        d_indices = entry_indices_set(d)
        if isinstance(d_preset, str) and d_preset and d_preset in added_presets:
            continue
        if d_indices and d_indices.issubset(accounted_indices):
            continue
        remaining_deferred.append(d)

    merged["added"] = added_list
    merged["skipped"] = skipped_list
    merged["deferred"] = remaining_deferred

    summary = {
        "added_entries": len(added_list),
        "skipped_entries": len(skipped_list),
        "deferred_entries": len(remaining_deferred),
        "unique_accounted_indices": len(accounted_indices),
    }
    return merged, summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate and idempotently batch-install staged bitmap font presets."
    )
    parser.add_argument(
        "--manifests",
        nargs="+",
        required=True,
        type=Path,
        help="One or more staging_manifest.json files to validate and install.",
    )
    parser.add_argument(
        "--progress-json",
        type=Path,
        default=None,
        help="Optional progress.json path to update idempotently.",
    )
    parser.add_argument(
        "--workspace-repo",
        type=Path,
        default=DEFAULT_WS_REPO,
        help="Path to softwear-lab/machine-knitting-workspace.",
    )
    parser.add_argument(
        "--app-repo",
        type=Path,
        default=DEFAULT_APP_REPO,
        help="Path to softwear-lab/bitmap-alphabet-chart.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run full pre-flight validation without modifying any file.",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip running <app-repo>/tests/test_alphabet.py after install.",
    )
    args = parser.parse_args()

    ws_repo = args.workspace_repo.resolve()
    app_repo = args.app_repo.resolve()
    manifest_paths = [p.resolve() for p in args.manifests]
    progress_path = args.progress_json.resolve() if args.progress_json is not None else None

    errors, validated_added, validated_skipped, bac, progress_data = validate_all(
        manifest_paths=manifest_paths,
        ws_repo=ws_repo,
        app_repo=app_repo,
        progress_json_path=progress_path,
    )

    if errors:
        print(
            json.dumps(
                {
                    "ok": False,
                    "dry_run": args.dry_run,
                    "error_count": len(errors),
                    "errors": errors,
                },
                indent=2,
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1)

    manifest_preset_ids = [item["preset"] for item in validated_added]

    merged_progress: dict[str, Any] | None = None
    progress_summary: dict[str, int] | None = None
    if progress_data is not None:
        merged_progress, progress_summary = merge_progress_data(
            progress_data, validated_added, validated_skipped
        )

    if args.dry_run:
        _, existing_db = read_fonts_data_js(app_repo / "fonts-data.js")
        virtual_order = compute_ordered_font_ids(
            ws_repo,
            list(existing_db.keys()),
            manifest_preset_ids,
            include_manifest_virtually=True,
        )
        summary: dict[str, Any] = {
            "dry_run": True,
            "manifests_processed": len(manifest_paths),
            "validated_presets": manifest_preset_ids,
            "skipped_entries": len(validated_skipped),
            "total_fonts_after": len(virtual_order),
            "tests_run": False,
        }
        if progress_summary is not None:
            summary["progress_summary"] = progress_summary
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return

    # Perform dual-repo installation
    install_font_files(validated_added, ws_repo, app_repo)
    total_fonts = rebuild_fonts_data_js(ws_repo, app_repo, manifest_preset_ids, bac)
    update_index_html_batch(app_repo / "index.html", validated_added)
    update_readme_batch(app_repo / "README.md", validated_added, total_fonts)
    update_skill_md_batch(
        ws_repo / ".agents" / "skills" / "bitmap-alphabet-chart" / "SKILL.md",
        validated_added,
    )

    if progress_path is not None and merged_progress is not None:
        progress_path.parent.mkdir(parents=True, exist_ok=True)
        progress_path.write_text(
            json.dumps(merged_progress, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    tests_run = False
    if not args.skip_tests:
        test_script = app_repo / "tests" / "test_alphabet.py"
        res = subprocess.run(
            [sys.executable, str(test_script)],
            cwd=str(app_repo),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if res.stdout:
            print(res.stdout, end="", file=sys.stderr)
        if res.stderr:
            print(res.stderr, end="", file=sys.stderr)
        if res.returncode != 0:
            raise SystemExit(res.returncode)
        tests_run = True

    summary = {
        "dry_run": False,
        "manifests_processed": len(manifest_paths),
        "validated_presets": manifest_preset_ids,
        "skipped_entries": len(validated_skipped),
        "total_fonts_after": total_fonts,
        "tests_run": tests_run,
    }
    if progress_summary is not None:
        summary["progress_summary"] = progress_summary
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
