#!/usr/bin/env python3
"""Fetch one ready-to-use random image prompt from the Prompt API (headless).

Order of attempts:
  1. GET /api/random-outfit/all      -> text/plain, ready to paste
  2. GET /api/prompts/random/all     -> JSON single random doc
  3. GET /api/prompts/global         -> JSON list, pick a random entry
  4. Firestore REST fallback         -> public, but free-tier quota may 429

NOTE: the host is behind an AI-Studio JS cookie-check gate that plain HTTP
clients usually cannot pass (you'll get a 302 to /__cookie_check.html). On a
browser agent, prefer navigating to the endpoint in the browser and reading the
response — this script is the fallback. Prints the prompt text to stdout; exits
non-zero if every path is blocked.

Usage:
    python fetch_random_prompt.py [--host URL]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

import requests

DEFAULT_HOST = "https://ais-dev-523v2aetrapiywj4uqmn7u-109671991545.asia-southeast1.run.app"
FIRESTORE = (
    "https://firestore.googleapis.com/v1/projects/gen-lang-client-0729304290/"
    "databases/ai-studio-a5fcd6f6-7a22-4d5d-b310-afab4361d2bf/documents:runQuery"
)


def _gated(resp: requests.Response) -> bool:
    """True if we hit the cookie-check gate instead of real data."""
    if "__cookie_check" in resp.url or "Cookie check" in resp.text[:400]:
        return True
    ctype = resp.headers.get("content-type", "")
    return resp.status_code >= 300 or ("html" in ctype and "<html" in resp.text[:200].lower())


def try_text(session: requests.Session, host: str) -> str | None:
    try:
        r = session.get(f"{host}/api/random-outfit/all", timeout=40)
        if not _gated(r) and r.text.strip():
            return r.text.strip()
    except requests.RequestException:
        pass
    return None


def try_json_single(session: requests.Session, host: str) -> str | None:
    try:
        r = session.get(f"{host}/api/prompts/random/all", timeout=40)
        if not _gated(r):
            return _prompt_from_doc(r.json())
    except (requests.RequestException, json.JSONDecodeError):
        pass
    return None


def try_json_list(session: requests.Session, host: str) -> str | None:
    try:
        r = session.get(f"{host}/api/prompts/global", timeout=40)
        if not _gated(r):
            data = r.json()
            items = data if isinstance(data, list) else data.get("prompts") or data.get("data")
            if items:
                return _prompt_from_doc(random.choice(items))
    except (requests.RequestException, json.JSONDecodeError):
        pass
    return None


def try_firestore() -> str | None:
    body = {
        "structuredQuery": {
            "from": [{"collectionId": "prompts"}],
            "orderBy": [{"field": {"fieldPath": "createdAt"}, "direction": "DESCENDING"}],
        }
    }
    try:
        r = requests.post(FIRESTORE, json=body, timeout=40)
        rows = [row["document"] for row in r.json() if "document" in row]
        if not rows:
            return None
        doc = random.choice(rows)
        fields = doc.get("fields", {})
        initial = fields.get("initialPrompt", {}).get("stringValue", "")
        outfit = fields.get("jsonResult", {}).get("stringValue", "")
        return (initial + "\n\n" + outfit).strip() or None
    except (requests.RequestException, json.JSONDecodeError, KeyError):
        return None


def _prompt_from_doc(doc: dict) -> str | None:
    if not isinstance(doc, dict):
        return None
    initial = doc.get("initialPrompt") or doc.get("initialprompt") or ""
    outfit = doc.get("jsonResult") or doc.get("subject_outfit") or ""
    if isinstance(outfit, (dict, list)):
        outfit = json.dumps(outfit, ensure_ascii=False)
    combined = f"{initial}\n\n{outfit}".strip()
    return combined or None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default=os.environ.get("PROMPT_API_HOST", DEFAULT_HOST))
    args = ap.parse_args()

    session = requests.Session()
    session.headers.update({"User-Agent": "higgs-motion-automation/1.0"})

    for attempt in (
        lambda: try_text(session, args.host),
        lambda: try_json_single(session, args.host),
        lambda: try_json_list(session, args.host),
        try_firestore,
    ):
        prompt = attempt()
        if prompt:
            print(prompt)
            return

    sys.exit(
        "Could not fetch a prompt headlessly (cookie-gate + Firestore quota).\n"
        "Fetch it in the browser: navigate to "
        f"{args.host}/api/random-outfit/all and read the response."
    )


if __name__ == "__main__":
    main()
