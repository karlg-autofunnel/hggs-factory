# Connecting Higgsfield — device link first

**Audience:** the automation agent (OpenClaw / maxagent on a remote box, or any
local agent) that needs to connect a Higgsfield account before generating
anything (SKILL.md → *Phase 1*).

**Priority (match the non-Wavespeed factory skill):**

1. **Device link** — preferred, try first
2. **Direct login** — only when the agent runs on the user's own machine
3. **Credentials import** — fallback if device link fails

---

## Method 1 — Device link (PREFERRED)

This is the default path for cloud, headless, container, and remote agents.
It avoids localhost-redirect pain for the user.

### What a device link looks like

```
https://higgsfield.ai/device?code=x2xtVzitt220CHr7DDOgeg
```

The `code` is a **one-time device code issued by Higgsfield's server**. It is:

- **Server-minted** — only exists because an auth/pairing flow was *started*. You
  cannot invent it, guess it, or build the URL by hand.
- **Single-use** — once approved (or expired) it is dead.
- **Short-lived** — typically a few minutes. If the user is slow, start over.

The sample above is **format only**. Pasting an old or example code gives the
user a broken link.

> TL;DR: Never "make" the link. **Run the login flow**, send the URL it prints.

### Steps

1. On the **agent machine**, run:

   ```bash
   higgsfield auth login
   ```

2. Capture the printed device URL, e.g. `https://higgsfield.ai/device?code=XXXXX`.
   Prefer this short device page over a long `clerk.higgsfield.ai/oauth/authorize...`
   URL when both appear — device link is what you send the user.

3. Send the user only that URL. Template:

   > **Connect your Higgsfield account.** Open this link in your browser, sign in
   > if needed, then approve:
   >
   > `<paste the exact URL from this run>`
   >
   > I'll wait — tell me once you've approved (the link expires in a few minutes).

4. Leave the login command waiting until it prints success (or times out).

5. Verify (see **Verify** below) before any generation.

### Why this is preferred

- User approves from phone or laptop — no need for a browser on the agent box.
- Works on cloud instances, containers, and headless servers.
- No SSH tunnel required when a real `higgsfield.ai/device?code=...` link is issued.
- Same playbook as the non-Wavespeed factory skill.

---

## Method 2 — Direct login (local machine with browser only)

Use only when the agent is running **on the user's own computer** (not a remote box):

1. Tell the user to run `higgsfield auth login` in a terminal on that machine.
2. Their browser opens; they sign in; done.
3. Verify with `higgsfield account status`.

If device link is available, still prefer Method 1.

---

## Method 3 — Credentials import (fallback)

If device link fails, expires repeatedly, or the user prefers paste-based setup:

1. On **their** computer: `npm install -g @higgsfield/cli` (if needed).
2. They run `higgsfield auth login` and sign in.
3. They open and paste the contents of:
   - Unix: `~/.higgsfield/credentials.json`
   - Windows: `C:\Users\<you>\.higgsfield\credentials.json`
4. On the **agent machine**, write that JSON to `~/.higgsfield/credentials.json`
   (create the directory if needed). Optionally copy `config.json` the same way.
5. Verify with `higgsfield account status`.

This is a revocable login token, not a password. Never ask for the Higgsfield
password itself.

SCP variant (laptop already logged in, agent is SSH-reachable):

```bash
scp ~/.higgsfield/credentials.json ~/.higgsfield/config.json <user>@<agent-host>:~/.higgsfield/
```

Then on the agent: `higgsfield account status`.

---

## ⚠️ Two-machine trap

Each machine has its **own** `~/.higgsfield/credentials.json`. Logging in on your
laptop does **nothing** for OpenClaw/EC2 until credentials land on that box
(Method 1 device approve on the agent session, or Method 3 import).

If the CLI only prints a long `clerk.higgsfield.ai/oauth/authorize...` URL that
redirects to `http://localhost:8765/callback`, and the user opens it on their
laptop, the callback hits **their** localhost — not the agent. In that case:

1. Prefer a real `https://higgsfield.ai/device?code=...` link if the flow emits one.
2. Or fall back to Method 3 (credentials import).
3. Or tunnel the callback before they approve:
   ```bash
   ssh -L 8765:localhost:8765 <user>@<agent-host>
   ```

Do **not** lead with tunnels or raw OAuth authorize URLs. Lead with device link;
use tunnel/import only when device link is unavailable.

---

## Verify it worked

After any method:

```bash
higgsfield auth token       # non-empty = a token is stored
higgsfield account status   # should return credits, not an auth error
```

If `account status` returns credits, report **"Higgsfield connected"** and continue
to Phase 2. If it still fails, start over with a **fresh** `higgsfield auth login`
and a new device link — never reuse an old one.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Link 404s / "invalid or expired code" | Code reused, expired, or fabricated | Re-run `higgsfield auth login`; send the **fresh** device URL immediately |
| User sees sign-in, not "approve" | Not logged into higgsfield.ai in that browser | Have them sign in; page returns to approve (`?rp=/device...`) |
| Laptop "connected" but agent still auth-fails | Two machines; token only on laptop | Use Method 1 on the agent, or Method 3 import onto the agent |
| Long OAuth URL + callback never completes | Callback hit user's localhost | Prefer device link; else Method 3 or SSH `-L 8765:localhost:8765` |
| `Session expired` / `Not authenticated` later | Token lapsed | Method 1 again (`higgsfield auth login` + new device link) |
| Port already in use | Stale `auth login` still waiting | Kill it, or `higgsfield auth login --port <free-port>` |

---

## Cheat sheet

1. **Device link first** — `higgsfield auth login` on agent → send
   `https://higgsfield.ai/device?code=...` → user approves → verify.
2. **Direct login** only on the user's own machine.
3. **Credentials import** if device link fails.
4. Never invent or reuse `?code=` values.
5. Always verify with `higgsfield account status` before generating.
