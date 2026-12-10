#!/usr/bin/env python3
"""Resumable parallel Google Drive file mover using gdrive mutate mv."""

import argparse
import concurrent.futures
import json
import os
import random
import subprocess
import threading
import time

FOLDER_MIME = "application/vnd.google-apps.folder"


def main() -> None:
    parser = argparse.ArgumentParser(description="Move Google Drive files into target subfolders from a move plan JSON.")
    parser.add_argument("--drive-items", required=True, help="JSON snapshot from `gdrive readonly ls <FOLDER_ID> --json`.")
    parser.add_argument("--plan", required=True, help="JSON mapping `{filename: destination_folder_id}` for every file.")
    parser.add_argument("--checkpoint", required=True, help="Path to moved.json checkpoint file.")
    parser.add_argument("--workers", type=int, default=6, help="Concurrent gdrive mv workers (default: 6).")
    parser.add_argument("--retries", type=int, default=7, help="Max retry attempts per file (default: 7).")
    args = parser.parse_args()

    items = json.load(open(args.drive_items))
    files = [x for x in items if x.get("mimeType") != FOLDER_MIME]
    plan = json.load(open(args.plan))

    live_names = {x["name"] for x in files}
    plan_names = set(plan.keys())
    extra_in_plan = plan_names - live_names
    missing_from_plan = live_names - plan_names
    if extra_in_plan:
        raise SystemExit(f"Plan references {len(extra_in_plan)} filename(s) not in Drive snapshot, e.g. {sorted(extra_in_plan)[:5]}")
    if missing_from_plan:
        raise SystemExit(f"Plan is missing {len(missing_from_plan)} Drive file(s), e.g. {sorted(missing_from_plan)[:5]}")

    moved = json.load(open(args.checkpoint)) if os.path.exists(args.checkpoint) else {}
    os.makedirs(os.path.dirname(os.path.abspath(args.checkpoint)), exist_ok=True)
    lock = threading.Lock()
    done_count = len(moved)
    failures = []

    tasks = [(x["name"], x["id"], plan[x["name"]]) for x in files if x["name"] not in moved]
    print(f"Total files: {len(files)} | Already moved: {len(moved)} | Remaining: {len(tasks)}", flush=True)

    def save_checkpoint() -> None:
        tmp = args.checkpoint + ".tmp"
        with open(tmp, "w") as f:
            json.dump(moved, f, indent=2, sort_keys=True)
        os.replace(tmp, args.checkpoint)

    def move_one(task):
        nonlocal done_count
        fn, fid, dest = task
        last_err = ""
        for attempt in range(args.retries):
            res = subprocess.run(["gdrive", "mutate", "mv", fid, dest], capture_output=True, text=True)
            if res.returncode == 0:
                with lock:
                    moved[fn] = {"id": fid, "dest": dest}
                    done_count += 1
                    if done_count % 50 == 0 or done_count == len(files):
                        save_checkpoint()
                        print(f"Progress: {done_count}/{len(files)}", flush=True)
                return True
            last_err = (res.stderr or res.stdout).strip()
            wait = min(32.0, float(2 ** attempt)) + random.uniform(0.1, 0.8)
            time.sleep(wait)
        with lock:
            failures.append((fn, fid, dest, last_err))
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(move_one, tasks))

    save_checkpoint()
    print(f"DONE: moved={len(moved)}/{len(files)}, failures={len(failures)}", flush=True)
    if failures or len(moved) != len(files):
        print("Sample failures:", failures[:10], flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
