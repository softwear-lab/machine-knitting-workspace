#!/usr/bin/env python3
"""Resumable, rate-limit-safe Google Drive uploader for extracted chart PNGs."""

import argparse
import glob
import json
import os
import random
import subprocess
import sys
import time


def parse_drive_id(stdout: str) -> str:
    text = stdout.strip()
    if not text:
        return ""
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return str(data.get("id") or data.get("fileId") or "")
    except json.JSONDecodeError:
        pass
    for line in text.splitlines():
        if "ID:" in line:
            return line.split("ID:", 1)[1].strip().rstrip(")")
    return text


def upload_one(filepath: str, parent_id: str, max_retries: int) -> str:
    last_err = ""
    for attempt in range(max_retries):
        res = subprocess.run(
            ["gdrive", "mutate", "upload", filepath, "--parent", parent_id, "--json"],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            drive_id = parse_drive_id(res.stdout)
            if drive_id:
                return drive_id
            last_err = f"Upload succeeded but Drive ID not found in stdout: {res.stdout!r}"
        else:
            last_err = (res.stderr or res.stdout).strip()
        wait = min(32.0, float(2 ** attempt)) + random.uniform(0.1, 0.8)
        time.sleep(wait)
    raise RuntimeError(f"Failed to upload {os.path.basename(filepath)} after {max_retries} attempts: {last_err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload extracted chart PNGs to Google Drive with resumable checkpointing.")
    parser.add_argument("--charts-dir", required=True, help="Directory containing verified chart PNG files.")
    parser.add_argument("--parent-id", required=True, help="Destination Google Drive folder ID.")
    parser.add_argument("--manifest", required=True, help="Path to uploaded.json checkpoint file.")
    parser.add_argument("--delay", type=float, default=0.35, help="Pause in seconds between uploads (default: 0.35).")
    parser.add_argument("--retries", type=int, default=6, help="Max retry attempts per file (default: 6).")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.charts_dir, "*.png")))
    if not files:
        raise SystemExit(f"No PNG files found in {args.charts_dir}")

    uploaded = json.load(open(args.manifest)) if os.path.exists(args.manifest) else {}
    os.makedirs(os.path.dirname(os.path.abspath(args.manifest)), exist_ok=True)

    pending = [fp for fp in files if os.path.basename(fp) not in uploaded]
    print(f"Total PNGs: {len(files)} | Already uploaded: {len(files) - len(pending)} | Pending: {len(pending)}", flush=True)

    failures = []
    for idx, fp in enumerate(pending, start=1):
        name = os.path.basename(fp)
        try:
            drive_id = upload_one(fp, args.parent_id, args.retries)
            uploaded[name] = drive_id
            tmp = args.manifest + ".tmp"
            with open(tmp, "w") as f:
                json.dump(uploaded, f, indent=2, sort_keys=True)
            os.replace(tmp, args.manifest)
            if idx % 10 == 0 or idx == len(pending):
                print(f"Uploaded {len(uploaded)}/{len(files)} ({name} -> {drive_id})", flush=True)
            if args.delay > 0 and idx < len(pending):
                time.sleep(args.delay)
        except Exception as exc:
            failures.append((name, str(exc)))
            print(f"ERROR: {exc}", file=sys.stderr, flush=True)

    print(f"DONE: uploaded={len(uploaded)}/{len(files)}, failures={len(failures)}", flush=True)
    if failures or len(uploaded) != len(files):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
