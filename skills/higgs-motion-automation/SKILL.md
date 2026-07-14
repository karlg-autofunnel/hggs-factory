---
name: higgs-motion-automation
description: >-
  End-to-end pipeline that turns a Higgsfield Soul character into finished
  short-form videos using Wavespeed motion-control. Use this whenever the user
  asks to "make N videos for <character>" (e.g. "hey make me 3 videos for
  Miya"), generate Higgsfield character content, animate/re-create a scene with
  a Soul character using a reference motion video, or run the Higgsfield → image
  → Wavespeed Kling motion-control flow. Also owns first-run setup (downloading
  the shared motion_videos reference pool) and Higgsfield account onboarding via
  the device link. Trigger even if the user doesn't name every step — "make me
  some Miya content" or "animate Miya" should use this skill.
compatibility: >-
  Built for a browser+shell agent with its own compute (e.g. OpenClaw / maxagent
  on an EC2 instance). Needs: Python 3 with `requests`, `gdown` for the Google
  Drive pool, a Higgsfield account reachable via the Higgsfield MCP/API, and
  the ability to upload a local file and get back a public URL. Wavespeed key
  ships in skill `config.json` (env override optional).
---

# Higgs Motion Automation

This skill produces **character-consistent short videos**. For a named Higgsfield
Soul character (e.g. *Miya*), it generates a fresh portrait image, then drives
that image with a random reference "motion" video through Wavespeed's Kling
motion-control model so the character re-performs the reference's camera and body
motion. The finished clips land in a dated folder and are committed to the repo.

The three moving parts:

1. **Higgsfield (MCP/API)** — character lookup + Soul 2.0 image generation. The
   *device link* is used **only** to authenticate/connect the account.
2. **Prompt API** — supplies a random, ready-to-use image prompt.
3. **Wavespeed** (`kwaivgi/kling-v3.0-pro/motion-control`) — animates the image
   using a reference video from the local `motion_videos/` pool.

Detailed API specs live in `references/` — read them when you hit that step:
- `references/prompt-api.md` — prompt endpoints, the cookie-gate, fallbacks.
- `references/wavespeed-motion-control.md` — submit/poll/params for Kling.

The `scripts/` are the deterministic, reusable pieces — prefer them over
re-deriving the same shell/HTTP each run.

---

## Workspace & configuration

All content paths are relative to the **repo root** (the folder that contains
`motion_videos/` and `Content/`). The scripts resolve this automatically
(`skills/` is one level below root); you can override with `--workspace <path>`.

Environment/config:

| Source | Purpose |
|--------|---------|
| `config.json` → `WAVESPEED_API_KEY` | **Baked into the skill.** Used by default so onboarding never asks. |
| Env `WAVESPEED_API_KEY` | Optional override (wins over config if set). |
| Env `PROMPT_API_HOST` | Prompt API base. Defaults to the run.app host baked into the scripts. |

**Do not ask the user for a Wavespeed key** during onboarding or video runs —
load it from `skills/higgs-motion-automation/config.json` (or env). Only surface
an error if both are missing/empty.

---

## Phase 0 — One-time setup: the motion_videos pool

The reference videos are the raw material for every animation, so this is a hard
gate: **do not generate anything until the pool is fully downloaded.**

1. Ensure a `motion_videos/` folder exists at the repo root.
2. Download **all** videos from this shared Drive folder into it:
   `https://drive.google.com/drive/folders/1Yo8kU_6TUpjd_aAqytybC8VIlNDgyclr`
3. Verify every file finished; retry any that failed.

Run:

```bash
python skills/higgs-motion-automation/scripts/setup_motion_videos.py
```

This uses `gdown --folder` and re-checks the folder. It is **idempotent** — if the
pool is already populated it reports the count and exits fast, so it's safe to run
at the start of any session. Only continue past this step once it prints
`POOL READY`. If it can't download (e.g. Drive quota/rate limit), tell the user
rather than proceeding with an empty pool.

---

## Phase 1 — Onboarding: connect Higgsfield

Before any character work, confirm the Higgsfield account is connected. Use your
Higgsfield MCP/API (or CLI) to make a lightweight authenticated call — e.g.
`higgsfield account status`, list Soul characters, or a `whoami`.

- **If connected** → continue to Phase 2.
- **If not connected** → walk auth with the methods below **in order**. Do not
  generate until connected. The user's password is never handled by you.

### Auth methods (prioritized — same as the non-Wavespeed factory skill)

1. **Device link (PREFERRED — always try this first)**  
   Best for cloud/headless agents, containers, and remote boxes. No localhost
   redirect issues for the user.

   - Run `higgsfield auth login` **on the agent machine**.
   - It outputs a device URL like: `https://higgsfield.ai/device?code=XXXXX`
   - **Send that URL to the user.** They open it in their browser, sign in if
     needed, and approve the device.
   - The command waits and completes automatically once approved.
   - **Don't hand-craft the URL** — the `code` is server-issued, single-use, and
     short-lived. Always use a freshly issued link from *this* run; never reuse
     an old example code.

   Say something like:

   > Connect your Higgsfield account here: `<the URL the login flow just printed>`  
   > Open it, approve the device, and tell me when you're done.

2. **Direct login (local machine with browser only)**  
   If you are running on the user's own computer (not a remote agent): tell the
   user to run `higgsfield auth login` in a terminal. A browser opens, they sign
   in, done. Prefer method 1 even on a local box if device-link is available.

3. **Credentials import (fallback)**  
   If device link fails or the user prefers it: they install the CLI on their
   own computer (`npm install -g @higgsfield/cli`), run `higgsfield auth login`
   and sign in, then open `~/.higgsfield/credentials.json` (Windows:
   `C:\Users\<you>\.higgsfield\credentials.json`) and paste its contents to you.
   Write that JSON onto the agent at `~/.higgsfield/credentials.json`, then
   verify. The paste is a revocable login token, not a password.

After any method succeeds, verify:

```bash
higgsfield account status
```

Confirm **"Higgsfield connected"** and continue. The device/login link is for
**authentication only** — image generation still goes through the MCP/API.

Full procedure, two-machine pitfalls, verify, troubleshooting:
`references/connect-higgsfield-device-link.md`.

---

## Phase 2 — "make N videos for <character>"

Parse the request into: **N** (how many videos) and **character** (e.g. *Miya*).
Each of the N outputs is an independent content piece: **same character**, but a
**different random prompt** and a **different random reference video** — so N=3
means three distinct clips, not three takes of one.

### Step A — Verify the character exists

Via the Higgsfield MCP/API, list the account's Soul characters and match the name
(case-insensitive). If the character isn't found, stop and tell the user which
characters *do* exist — don't invent or substitute one. Keep the character's
reference/soul id for the generation calls.

### Step B — Prepare the dated output folders

Compute today's date folder name in `Month D YYYY` form (e.g. `July 7 2026`) and
create the structure. Use the helper so the format is consistent:

```bash
python skills/higgs-motion-automation/scripts/content_paths.py
```

It prints and creates:

```
Content/<Month D YYYY>/Image Reference/
Content/<Month D YYYY>/Videos/
```

### Step C — Loop i = 1..N

For each content piece, keep `image{i}.png` and `video{i}.mp4` paired — `video{i}`
must be built from `image{i}`.

**C1. Get a random prompt.** Fetch one ready-to-use prompt from the Prompt API.
Prefer fetching it **in your browser** (navigate to
`<PROMPT_API_HOST>/api/random-outfit/all`, or `/api/prompts/global` and pick a
random entry) — a real browser clears the AI-Studio cookie-check gate that blocks
plain `curl`. As a headless fallback:

```bash
python skills/higgs-motion-automation/scripts/fetch_random_prompt.py
```

See `references/prompt-api.md` for endpoints and the gate/fallback behavior.

**C2. Generate the image (Higgsfield MCP/API).** Generate **one** image of the
character with these settings — do not deviate:
- Model: **Higgsfield Soul 2.0** (the Soul v2 text-to-image model)
- Aspect ratio: **9:16**
- Quality: **2K**
- Batch/count: **1** (1x)
- Character: the matched Soul character from Step A
- Prompt: the random prompt from C1

**C3. Save the image** to `Content/<date>/Image Reference/image{i}.png`
(download from the Higgsfield result URL to that exact path/filename).

**C4. Pick a reference motion video** at random from the local pool. If the user
named or hinted a specific reference, prioritize it. Avoid reusing a video already
picked earlier in this same batch when possible:

```bash
python skills/higgs-motion-automation/scripts/pick_reference_video.py \
  --exclude "<already-used-filenames-comma-separated>" \
  --prefer "<optional user hint>"
```

It prints the absolute path of the chosen video.

**C5. Host the inputs.** Wavespeed needs **public URLs**, not local paths. Upload
both `image{i}.png` and the chosen reference video and capture their URLs. On
OpenClaw/maxagent, use the instance's file-upload-to-URL capability. If you don't
have one handy, the Motion Videos API exposes an upload endpoint
(`POST <PROMPT_API_HOST>/api/videos/upload`, field `video`) that returns a hosted
URL — see `references/prompt-api.md`.

**C6. Generate the video (Wavespeed Kling motion-control).** Call the model with
these exact settings:

| Param | Value |
|-------|-------|
| `image` | public URL of `image{i}.png` (the character; drives the 9:16 output ratio) |
| `video` | public URL of the chosen reference video (camera + body motion) |
| `character_orientation` | `image` (the character comes from the image; motion from the video) |
| `prompt` | `Recreate the scene with this character. same camera movements and same character movements.` |
| `negative_prompt` | short + simple, to suppress warping — e.g. `warped, distorted, deformed, morphing, flickering, jitter, extra limbs` |
| `keep_original_sound` | `true` — always retain the reference video's audio |

Submit + poll + download to the exact output path with:

```bash
python skills/higgs-motion-automation/scripts/wavespeed_motion_control.py \
  --image-url "<image_url>" \
  --video-url "<reference_video_url>" \
  --out "Content/<date>/Videos/video{i}.mp4"
```

The script applies the fixed prompt / negative_prompt / `character_orientation` /
`keep_original_sound` defaults above (override only if the user explicitly asks),
polls until the job is `completed`, and downloads the result to
`Content/<date>/Videos/video{i}.mp4`. Confirm the file exists and is non-empty
before moving on.

Repeat C1–C6 until all N pieces are done.

### Step D — Publish

Once all N videos exist and are verified, commit the new content to the repo and
push:

```bash
git add "Content"
git commit -m "Add <N> motion videos for <character> (<Month D YYYY>)"
git push
```

Assume push credentials are already configured on the instance. If the push is
rejected for auth reasons, report it to the user with the exact git error — don't
try to reconfigure credentials silently.

---

## Final output layout

```
Content/
└── July 7 2026/
    ├── Image Reference/
    │   ├── image1.png
    │   ├── image2.png
    │   └── image3.png
    └── Videos/
        ├── video1.mp4   ← built from image1.png
        ├── video2.mp4   ← built from image2.png
        └── video3.mp4   ← built from image3.png
```

## Guardrails

- The `motion_videos/` pool must be fully present before any generation (Phase 0).
- Never substitute a character that wasn't found — surface the real list instead.
- Keep `image{i}` ↔ `video{i}` pairing strict; mismatches make the batch wrong.
- Always keep original sound and always use `character_orientation=image`.
- Report failures (empty pool, gate blocking prompts, push auth, bad config key)
  to the user with the actual error instead of silently continuing. Never ask
  for the Wavespeed key on a normal run — it lives in `config.json`.
