#!/usr/bin/env python3
"""Generate one video with Wavespeed Kling v3.0 Pro Motion Control.

Submits the job, polls until it finishes, and downloads the result to --out.
The skill's fixed settings are applied by default (character_orientation=image,
the recreate-the-scene prompt, a short anti-warp negative prompt, and
keep_original_sound=true); override only if the user explicitly asks.

Requires WAVESPEED_API_KEY in the environment.

Usage:
    python wavespeed_motion_control.py \
        --image-url "https://.../image1.png" \
        --video-url "https://.../reference.mp4" \
        --out "Content/July 7 2026/Videos/video1.mp4"
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

SUBMIT_URL = "https://api.wavespeed.ai/api/v3/kwaivgi/kling-v3.0-pro/motion-control"
POLL_FALLBACK = "https://api.wavespeed.ai/api/v3/predictions/{id}/result"

# Skill root is one level up from scripts/
_SKILL_ROOT = Path(__file__).resolve().parent.parent
_CONFIG_PATH = _SKILL_ROOT / "config.json"

DEFAULT_PROMPT = (
    "Recreate the scene with this character. "
    "same camera movements and same character movements."
)
DEFAULT_NEGATIVE = "warped, distorted, deformed, morphing, flickering, jitter, extra limbs"


def load_api_key() -> str:
    """Prefer env var; fall back to skill config.json so onboarding never asks."""
    key = (os.environ.get("WAVESPEED_API_KEY") or "").strip()
    if key:
        return key
    if _CONFIG_PATH.is_file():
        try:
            data = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
            key = (data.get("WAVESPEED_API_KEY") or "").strip()
            if key:
                return key
        except (OSError, json.JSONDecodeError):
            pass
    return ""



def submit(api_key: str, image_url: str, video_url: str, prompt: str,
           negative: str, keep_sound: bool) -> tuple[str, str]:
    payload = {
        "image": image_url,
        "video": video_url,
        "character_orientation": "image",
        "prompt": prompt,
        "negative_prompt": negative,
        "keep_original_sound": keep_sound,
    }
    r = requests.post(
        SUBMIT_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if r.status_code >= 300:
        sys.exit(f"Submit failed [HTTP {r.status_code}]: {r.text[:500]}")
    data = r.json().get("data", {})
    pred_id = data.get("id")
    if not pred_id:
        sys.exit(f"No prediction id in submit response: {r.text[:500]}")
    poll_url = (data.get("urls") or {}).get("get") or POLL_FALLBACK.format(id=pred_id)
    return pred_id, poll_url


def poll(api_key: str, poll_url: str, timeout_s: int = 900, interval_s: int = 5) -> str:
    headers = {"Authorization": f"Bearer {api_key}"}
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(poll_url, headers=headers, timeout=40)
        if r.status_code >= 300:
            sys.exit(f"Poll failed [HTTP {r.status_code}]: {r.text[:500]}")
        data = r.json().get("data", {})
        status = data.get("status")
        if status == "completed":
            outputs = data.get("outputs") or []
            if not outputs:
                sys.exit("Job completed but returned no outputs.")
            return outputs[0]
        if status == "failed":
            sys.exit(f"Job failed: {data.get('error') or r.text[:500]}")
        print(f"  status={status} ...", flush=True)
        time.sleep(interval_s)
    sys.exit("Timed out waiting for the video to finish.")


def download(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=120) as r:
        if r.status_code >= 300:
            sys.exit(f"Download failed [HTTP {r.status_code}] for {url}")
        with open(out, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 16):
                if chunk:
                    fh.write(chunk)
    if out.stat().st_size == 0:
        sys.exit(f"Downloaded file is empty: {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image-url", required=True, help="Public URL of the character image")
    ap.add_argument("--video-url", required=True, help="Public URL of the reference motion video")
    ap.add_argument("--out", required=True, help="Output path for the .mp4")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--negative-prompt", default=DEFAULT_NEGATIVE)
    ap.add_argument("--no-sound", action="store_true", help="Do NOT keep original sound (default: keep)")
    args = ap.parse_args()

    api_key = load_api_key()
    if not api_key:
        sys.exit(
            "WAVESPEED_API_KEY missing. Set env WAVESPEED_API_KEY or add it to "
            f"{_CONFIG_PATH}"
        )


    out = Path(args.out).expanduser()
    print(f"Submitting motion-control job -> {out}")
    pred_id, poll_url = submit(
        api_key, args.image_url, args.video_url,
        args.prompt, args.negative_prompt, keep_sound=not args.no_sound,
    )
    print(f"  prediction id: {pred_id}")
    result_url = poll(api_key, poll_url)
    print(f"  result: {result_url}")
    download(result_url, out)
    print(f"SAVED {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
