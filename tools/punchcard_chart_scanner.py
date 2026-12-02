#!/usr/bin/env python3
"""
CLI wrapper around the Softwear Lab Punchcard Scanner web app
(https://github.com/softwear-lab/punchcard-scanner).

Runs the exact same browser computer-vision pipeline as punchcard-scanner:
  1. Auto-detect corners & grid dimensions (columns x rows)
  2. Auto-adjust sliders by default (Threshold + Sampling Width / Sensitivity / Coverage + Margin)
  3. Optional Auto-Enhance Contrast (--auto-enhance, OFF by default) and Invert Polarity (--invert)
  4. Exports the exact 1-to-1 pixel binary PNG (1 pixel per cell) plus a side-by-side preview screenshot.

Usage:
  python3 tools/punchcard_chart_scanner.py --image photo.jpg --type filet
  python3 tools/punchcard_chart_scanner.py --image photo.jpg --type cross_stitch --auto-enhance
  python3 tools/punchcard_chart_scanner.py --image card.jpg --type punchcard --out card_24x60.png
"""

import argparse
import http.server
import json
import socketserver
import subprocess
import sys
import threading
from pathlib import Path


PUNCHCARD_SCANNER_REPO = "https://github.com/softwear-lab/punchcard-scanner.git"

TYPE_ALIASES = {
    "punchcard": "punchcard",
    "punch": "punchcard",
    "punch_card": "punchcard",
    "punch-card": "punchcard",
    "cross_stitch": "cross_stitch",
    "cross-stitch": "cross_stitch",
    "cross stitch": "cross_stitch",
    "crossstitch": "cross_stitch",
    "cross": "cross_stitch",
    "filet": "filet",
    "crochet_filet": "filet",
    "crochet-filet": "filet",
    "crochet filet": "filet",
}


def normalize_type(raw: str) -> str:
    key = raw.strip().lower()
    if key in TYPE_ALIASES:
        return TYPE_ALIASES[key]
    raise ValueError(
        f"Unsupported pattern type {raw!r}. Expected one of: punchcard, cross_stitch, filet."
    )


def resolve_app_dir(explicit_dir: str | None) -> Path:
    script_dir = Path(__file__).resolve().parent
    candidates = []
    if explicit_dir:
        candidates.append(Path(explicit_dir))
    candidates.extend([
        Path("/home/antigravity/softwear-lab/punchcard-scanner"),
        script_dir / "punchcard-scanner",
        script_dir.parent / "punchcard-scanner",
        script_dir.parent / ".agents/skills/punchcard-chart-scanner/assets",
        Path.cwd(),
    ])
    for cand in candidates:
        if (cand / "index.html").is_file() and (cand / "app.js").is_file():
            return cand.resolve()

    # Auto-clone softwear-lab/punchcard-scanner into tools/punchcard-scanner if missing
    clone_target = script_dir / "punchcard-scanner"
    if not clone_target.exists():
        res = subprocess.run(
            ["git", "clone", "--depth", "1", "-q", PUNCHCARD_SCANNER_REPO, str(clone_target)],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and (clone_target / "index.html").is_file():
            return clone_target.resolve()

    raise FileNotFoundError(
        "Could not locate punchcard-scanner assets (index.html + app.js). "
        "Clone https://github.com/softwear-lab/punchcard-scanner into tools/punchcard-scanner "
        "or pass --app-dir."
    )


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path):
    def handler_factory(*args, **kwargs):
        return QuietHandler(*args, directory=str(directory), **kwargs)

    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler_factory)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def set_slider_value(page, selector: str, value: int):
    page.evaluate(
        """([sel, val]) => {
            const el = document.querySelector(sel);
            if (!el) return;
            el.value = String(val);
            el.dispatchEvent(new Event('input', { bubbles: true }));
        }""",
        [selector, int(value)],
    )


def run_scan(args) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is required. Install with: pip install playwright && playwright install chromium"
        ) from exc

    image_path = Path(args.image).expanduser().resolve()
    if not image_path.is_file():
        raise FileNotFoundError(f"Input image not found: {image_path}")

    pattern_type = normalize_type(args.type)
    app_dir = resolve_app_dir(args.app_dir)

    httpd, port = start_static_server(app_dir)
    page_errors = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1440, "height": 960},
                accept_downloads=True,
            )
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle")

            # 1. Select pattern type before upload so auto-detect uses the right strategy
            page.click(f'label.pattern-type-option[data-type="{pattern_type}"]')

            # 2. Configure optional pre-scan flags (Auto-Enhance Contrast is OFF by default)
            if args.invert:
                page.check("#chk-invert")
            if args.auto_enhance:
                page.check("#chk-auto-enhance")

            # 3. Upload image -> automatically triggers detectCorners() + estimateGridDimensions() + digitize()
            page.set_input_files("#digitizer-file-input", str(image_path))
            page.wait_for_function(
                """() => {
                    const btn = document.getElementById('btn-download-digitized');
                    const c = document.getElementById('canvas-digitizer-preview');
                    return btn && !btn.disabled && c && c.width > 0 && c.height > 0;
                }""",
                timeout=20000,
            )
            page.wait_for_timeout(350)

            auto_detect_toast = page.inner_text("#toast .toast-message").strip()

            # 4. Optional manual grid-dimension overrides
            if args.cols is not None:
                page.fill("#digi-cols", str(args.cols))
                page.dispatch_event("#digi-cols", "input")
            if args.rows is not None:
                page.fill("#digi-rows", str(args.rows))
                page.dispatch_event("#digi-rows", "input")
            if args.cols is not None or args.rows is not None:
                page.wait_for_timeout(200)

            # 5. Auto-Adjust Sliders by default (unless --no-auto-tune)
            auto_tune_toast = None
            if not args.no_auto_tune:
                page.click("#btn-auto-tune")
                page.wait_for_timeout(350)
                auto_tune_toast = page.inner_text("#toast .toast-message").strip()

            # 6. Optional manual slider overrides
            override_applied = False
            if args.threshold is not None:
                set_slider_value(page, "#digi-threshold-slider", args.threshold)
                override_applied = True
            if args.radius is not None and pattern_type == "punchcard":
                set_slider_value(page, "#digi-radius-slider", args.radius)
                override_applied = True
            if args.sensitivity is not None and pattern_type == "cross_stitch":
                set_slider_value(page, "#digi-sensitivity-slider", args.sensitivity)
                override_applied = True
            if args.coverage is not None and pattern_type == "filet":
                set_slider_value(page, "#digi-coverage-slider", args.coverage)
                override_applied = True
            if args.margin is not None and pattern_type in ("cross_stitch", "filet"):
                set_slider_value(page, "#digi-margin-slider", args.margin)
                override_applied = True
            if override_applied:
                page.wait_for_timeout(200)

            cols = int(page.input_value("#digi-cols"))
            rows = int(page.input_value("#digi-rows"))

            sliders = {"threshold": int(page.input_value("#digi-threshold-slider"))}
            if pattern_type == "punchcard":
                sliders["radius_px"] = int(page.input_value("#digi-radius-slider"))
            elif pattern_type == "cross_stitch":
                sliders["sensitivity_pct"] = int(page.input_value("#digi-sensitivity-slider"))
                sliders["margin_pct"] = int(page.input_value("#digi-margin-slider"))
            else:
                sliders["coverage_pct"] = int(page.input_value("#digi-coverage-slider"))
                sliders["margin_pct"] = int(page.input_value("#digi-margin-slider"))

            # 7. Export exact 1-to-1 binary PNG via the app's Download button
            if args.out:
                out_path = Path(args.out).expanduser().resolve()
            else:
                suffix = "_enhanced" if args.auto_enhance else ""
                out_path = image_path.parent / f"{image_path.stem}_{cols}x{rows}{suffix}.png"
            out_path.parent.mkdir(parents=True, exist_ok=True)

            with page.expect_download() as dl_info:
                page.click("#btn-download-digitized")
            download = dl_info.value
            download.save_as(str(out_path))

            # 8. Save visual side-by-side workspace preview screenshot
            if args.preview:
                preview_path = Path(args.preview).expanduser().resolve()
            else:
                preview_path = out_path.with_name(f"{out_path.stem}_preview.png")
            preview_path.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(preview_path))

            browser.close()
    finally:
        httpd.shutdown()

    return {
        "image": str(image_path),
        "type": pattern_type,
        "cols": cols,
        "rows": rows,
        "auto_detect_toast": auto_detect_toast,
        "auto_tune_toast": auto_tune_toast,
        "auto_enhance": bool(args.auto_enhance),
        "invert": bool(args.invert),
        "sliders": sliders,
        "output_png": str(out_path),
        "preview_png": str(preview_path),
        "app_dir_used": str(app_dir),
        "page_errors": page_errors,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Scan a punchcard, cross-stitch, or crochet filet photo into a 1-to-1 binary PNG."
    )
    parser.add_argument("--image", required=True, help="Path to input photo or scan")
    parser.add_argument(
        "--type",
        required=True,
        help="Pattern type: punchcard, cross_stitch, or filet",
    )
    parser.add_argument("--out", help="Output path for the 1-to-1 binary PNG")
    parser.add_argument("--preview", help="Output path for the side-by-side preview screenshot PNG")
    parser.add_argument(
        "--auto-enhance",
        action="store_true",
        help="Enable Auto-Enhance Contrast (OFF by default; useful for dim or heavily shadowed photos)",
    )
    parser.add_argument(
        "--no-auto-tune",
        action="store_true",
        help="Skip Auto-Adjust Sliders (runs automatically by default)",
    )
    parser.add_argument(
        "--invert",
        action="store_true",
        help="Enable Invert Polarity (light marks on dark background)",
    )
    parser.add_argument("--cols", type=int, help="Optional manual Columns override")
    parser.add_argument("--rows", type=int, help="Optional manual Rows override")
    parser.add_argument("--threshold", type=int, help="Optional manual Threshold override (0-255)")
    parser.add_argument("--radius", type=int, help="Optional manual Sampling Width override (punchcard, 1-15)")
    parser.add_argument("--sensitivity", type=int, help="Optional manual Mark Sensitivity override (cross_stitch, 5-60)")
    parser.add_argument("--coverage", type=int, help="Optional manual Fill Coverage override (filet, 15-85)")
    parser.add_argument("--margin", type=int, help="Optional manual Border Inset Margin override (cross_stitch/filet, 0-35)")
    parser.add_argument("--app-dir", help="Optional path to punchcard-scanner directory (index.html + app.js)")

    args = parser.parse_args()
    result = run_scan(args)
    print(json.dumps(result, indent=2))
    if result["page_errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
