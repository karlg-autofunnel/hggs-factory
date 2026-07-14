#!/usr/bin/env python3
"""Phase 0 — download the shared motion_videos reference pool from Google Drive.

Idempotent: if the pool already has videos it just reports the count. Otherwise
it downloads the whole Drive folder with `gdown` and re-verifies. Prints
`POOL READY` on success — do not start any generation until you see that line.

Usage:
    python setup_motion_videos.py [--workspace PATH] [--min 1] [--force]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from content_paths import workspace_root

DRIVE_FOLDER_URL = (
    "https://drive.google.com/drive/folders/1Yo8kU_6TUpjd_aAqytybC8VIlNDgyclr"
)
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}


def count_videos(folder: Path) -> int:
    if not folder.is_dir():
        return 0
    return sum(1 for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXTS)


def download(folder: Path) -> None:
    if shutil.which("gdown") is None:
        sys.exit(
            "gdown is not installed. Install it first:\n"
            "    pip install gdown\n"
            "then re-run this script."
        )
    # gdown resolves and downloads every file in the shared folder.
    cmd = ["gdown", "--folder", DRIVE_FOLDER_URL, "-O", str(folder), "--remaining-ok"]
    print("Running:", " ".join(cmd), flush=True)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(
            "gdown failed (Drive rate-limit/quota or a private file is possible).\n"
            "Re-run, or download the folder manually into: " + str(folder)
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workspace", help="Repo root (default: auto-detected)")
    ap.add_argument("--min", type=int, default=1, help="Minimum videos to call the pool ready")
    ap.add_argument("--force", action="store_true", help="Re-download even if the pool looks populated")
    args = ap.parse_args()

    root = workspace_root(args.workspace)
    pool = root / "motion_videos"
    pool.mkdir(parents=True, exist_ok=True)

    existing = count_videos(pool)
    if existing >= args.min and not args.force:
        print(f"Pool already populated: {existing} videos in {pool}")
        print("POOL READY")
        return

    download(pool)

    final = count_videos(pool)
    print(f"Downloaded pool now has {final} videos in {pool}")
    if final < args.min:
        sys.exit(f"Expected at least {args.min} video(s) but found {final}. Not ready.")
    print("POOL READY")


if __name__ == "__main__":
    main()
