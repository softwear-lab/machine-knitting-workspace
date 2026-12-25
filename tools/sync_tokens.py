#!/usr/bin/env python3
"""
Sync shared Neo-CLI design tokens (tokens.css) from softwear-lab.github.io
to all sibling Softwear Lab web application repositories.

Usage:
  python3 tools/sync_tokens.py --check
  python3 tools/sync_tokens.py --apply
"""

import argparse
import difflib
import sys
from pathlib import Path

ROOT_PARENT = Path(__file__).resolve().parent.parent.parent
CANONICAL_REPO = "softwear-lab.github.io"
CANONICAL_FILE = ROOT_PARENT / CANONICAL_REPO / "tokens.css"

WEB_REPOS = [
    "knitting-chart-generator",
    "punchcard-scanner",
    "bitmap-alphabet-chart",
    "garment-shaping-calc",
    "stitch-library",
]


def discover_targets(root_parent: Path) -> list[Path]:
    targets = []
    seen = set()
    for name in WEB_REPOS:
        repo_dir = root_parent / name
        if repo_dir.is_dir():
            targets.append(repo_dir / "tokens.css")
            seen.add(name)
    # Also detect any additional sibling repo that already ships a tokens.css
    for child in sorted(root_parent.iterdir()):
        if not child.is_dir() or child.name == CANONICAL_REPO or child.name in seen:
            continue
        candidate = child / "tokens.css"
        if candidate.is_file():
            targets.append(candidate)
    return targets


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check or synchronize canonical tokens.css across Softwear Lab web repos."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Fail with non-zero exit code if any repo has drifted.")
    mode.add_argument("--apply", action="store_true", help="Copy canonical tokens.css into all sibling web repos.")
    parser.add_argument("--root", type=Path, default=ROOT_PARENT, help="Parent directory containing softwear-lab repos.")
    args = parser.parse_args()

    canonical_path = args.root / CANONICAL_REPO / "tokens.css"
    if not canonical_path.is_file():
        print(f"ERROR: Canonical tokens.css not found at {canonical_path}", file=sys.stderr)
        return 2

    canonical_text = canonical_path.read_text(encoding="utf-8")
    targets = discover_targets(args.root)
    if not targets:
        print("No sibling web repos found.", file=sys.stderr)
        return 1

    drifted = []
    for target in targets:
        rel = f"{target.parent.name}/{target.name}"
        if not target.is_file():
            if args.apply:
                target.write_text(canonical_text, encoding="utf-8")
                print(f"[CREATED] {rel}")
            else:
                print(f"[MISSING] {rel}")
                drifted.append(rel)
            continue

        current_text = target.read_text(encoding="utf-8")
        if current_text == canonical_text:
            print(f"[OK]      {rel}")
        else:
            if args.apply:
                target.write_text(canonical_text, encoding="utf-8")
                print(f"[SYNCED]  {rel}")
            else:
                print(f"[DRIFT]   {rel}")
                diff = list(
                    difflib.unified_diff(
                        current_text.splitlines(),
                        canonical_text.splitlines(),
                        fromfile=rel,
                        tofile=f"{CANONICAL_REPO}/tokens.css",
                        lineterm="",
                    )
                )
                for line in diff[:20]:
                    print("   ", line)
                if len(diff) > 20:
                    print(f"    ... ({len(diff) - 20} more diff lines)")
                drifted.append(rel)

    if args.check and drifted:
        print(f"\nFound {len(drifted)} drifted tokens.css file(s). Run with --apply to sync.", file=sys.stderr)
        return 1

    print("\nAll web repos match canonical tokens.css.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
