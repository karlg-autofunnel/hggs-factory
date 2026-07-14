#!/usr/bin/env python3
"""Pick a reference motion video from the local motion_videos/ pool.

Fully randomized by default. If the user hinted a specific reference, pass it via
--prefer (substring match, case-insensitive) and it wins when found. Pass
--exclude with a comma-separated list of filenames already used in the current
batch to avoid immediate repeats. Prints the absolute path of the chosen file.

Usage:
    python pick_reference_video.py [--workspace PATH] [--prefer TEXT] [--exclude "a.mp4,b.mp4"]
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from content_paths import workspace_root

VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}


def list_pool(pool: Path) -> list[Path]:
    if not pool.is_dir():
        return []
    return sorted(p for p in pool.iterdir() if p.suffix.lower() in VIDEO_EXTS)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workspace", help="Repo root (default: auto-detected)")
    ap.add_argument("--prefer", default="", help="Prioritize files whose name contains this text")
    ap.add_argument("--exclude", default="", help="Comma-separated filenames to skip this batch")
    args = ap.parse_args()

    pool = workspace_root(args.workspace) / "motion_videos"
    videos = list_pool(pool)
    if not videos:
        sys.exit(f"No videos found in {pool}. Run setup_motion_videos.py first.")

    excluded = {x.strip() for x in args.exclude.split(",") if x.strip()}

    # 1) Honor an explicit user preference first.
    if args.prefer:
        needle = args.prefer.strip().lower()
        matches = [v for v in videos if needle in v.name.lower()]
        if matches:
            print(random.choice(matches).resolve())
            return

    # 2) Random pick, preferring not-yet-used files in this batch.
    candidates = [v for v in videos if v.name not in excluded] or videos
    print(random.choice(candidates).resolve())


if __name__ == "__main__":
    main()
