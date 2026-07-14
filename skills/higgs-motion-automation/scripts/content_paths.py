#!/usr/bin/env python3
"""Resolve the workspace root and today's dated Content folders.

The workspace root is the repo folder that holds `motion_videos/` and
`Content/`. Since this script lives at `skills/higgs-motion-automation/scripts/`,
the default root is three levels up. Override with --workspace.

Running this directly prints the date-folder name and the two content
subfolders, creating them if missing:

    Content/<Month D YYYY>/Image Reference/
    Content/<Month D YYYY>/Videos/
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path


def workspace_root(override: str | None = None) -> Path:
    if override:
        return Path(override).expanduser().resolve()
    # scripts/ -> higgs-motion-automation/ -> skills/ -> repo root
    return Path(__file__).resolve().parents[3]


def date_folder_name(on: date | None = None) -> str:
    """Format like 'July 7 2026' — full month, no leading zero on the day."""
    on = on or date.today()
    return f"{on.strftime('%B')} {on.day} {on.year}"


def content_dirs(root: Path, when: date | None = None) -> tuple[Path, Path, Path]:
    base = root / "Content" / date_folder_name(when)
    image_dir = base / "Image Reference"
    video_dir = base / "Videos"
    return base, image_dir, video_dir


def ensure_dirs(root: Path, when: date | None = None) -> tuple[Path, Path, Path]:
    base, image_dir, video_dir = content_dirs(root, when)
    image_dir.mkdir(parents=True, exist_ok=True)
    video_dir.mkdir(parents=True, exist_ok=True)
    return base, image_dir, video_dir


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workspace", help="Repo root (default: auto-detected)")
    args = ap.parse_args()

    root = workspace_root(args.workspace)
    base, image_dir, video_dir = ensure_dirs(root)
    print(f"DATE_FOLDER={date_folder_name()}")
    print(f"BASE={base}")
    print(f"IMAGE_DIR={image_dir}")
    print(f"VIDEO_DIR={video_dir}")


if __name__ == "__main__":
    main()
