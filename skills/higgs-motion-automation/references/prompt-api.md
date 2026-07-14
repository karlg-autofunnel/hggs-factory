# Prompt API reference

Base host (default): `https://ais-dev-523v2aetrapiywj4uqmn7u-109671991545.asia-southeast1.run.app`
Override with the `PROMPT_API_HOST` env var. Read endpoints require **no auth**.

## Which endpoint to use

| Endpoint | Method | Returns | Use for |
|----------|--------|---------|---------|
| `/api/random-outfit/all` | GET | `text/plain` — a full, ready-to-paste image prompt (preset preamble + outfit JSON) | **Preferred** — drop straight into image generation |
| `/api/prompts/random/all` | GET | JSON — one random saved prompt document | Alternative single-random |
| `/api/prompts/global` | GET | JSON — list of global prompts | Fetch list, pick a random entry client-side |

`/api/random-outfit/all` accepts an optional `?preset=<url-encoded text>` to
prepend your own preamble; omit it to use the built-in character preset.

### Example response — `/api/prompts/random/all`
```json
{
  "id": "prompt-document-id",
  "userId": "user-google-id",
  "initialPrompt": "...",
  "jsonResult": { "subject_outfit": { "garment_style": "...", "...": "..." } },
  "createdAt": { "seconds": 1783329600, "nanoseconds": 0 }
}
```

### Example response — `/api/random-outfit/all` (raw text, no code-fence wrapping)
```text
initialprompt:
Ultra-realistic DSLR photo of a single woman, three-quarter portrait ... wide-angle 24mm/35mm, subject takes up ~50% of frame

{ "subject_outfit": { "garment_style": "swimwear", "garment_fit": "form-fitting", "...": "..." } }
```

## The cookie-check gate (important)

This host sits behind Google AI Studio's proxy. Plain HTTP clients get a
`302 Found` → `Location: /__cookie_check.html?return_url=...`, i.e. an HTML
"Cookie check" page instead of JSON. That page sets a cookie **via JavaScript**
and then redirects back, so `curl`/`requests` cannot pass it on their own.

**A real browser passes this gate automatically.** On a browser agent, the most
reliable path is to *navigate to the endpoint in the browser* and read the
JSON/text off the page. Use the headless script only as a fallback.

## Fallbacks (headless)

1. Retry with a persistent cookie jar (works if the gate isn't JS-only for that
   session). `scripts/fetch_random_prompt.py` does this.
2. **Firestore REST** (public, `allow list: if true`, no auth). Note: this is a
   free-tier database and can return `429 RESOURCE_EXHAUSTED` when its daily read
   quota is spent, so treat it as best-effort, not guaranteed.

   `POST https://firestore.googleapis.com/v1/projects/gen-lang-client-0729304290/databases/ai-studio-a5fcd6f6-7a22-4d5d-b310-afab4361d2bf/documents:runQuery`
   ```json
   {
     "structuredQuery": {
       "from": [{ "collectionId": "prompts" }],
       "orderBy": [{ "field": { "fieldPath": "createdAt" }, "direction": "DESCENDING" }]
     }
   }
   ```
   Parse the array, pick a random document, and read the outfit from
   `document.fields.jsonResult` (a `stringValue` holding escaped JSON, or a
   `mapValue`). Prefix with the character preset to build the final prompt.

## Motion Videos API (bonus — file hosting)

Same host also hosts video assets and can mint public URLs, handy for Wavespeed
inputs when the agent lacks its own upload:

| Endpoint | Method | Notes |
|----------|--------|-------|
| `POST /api/videos/upload` | POST | `multipart/form-data`, field `video`. Returns `{ filename, url, ... }`. |
| `GET /api/videos/random` | GET | Random video metadata incl. a public Supabase `url`. |
| `GET /api/videos/download/{filename}` | GET | Byte-range streamable download. |
| `GET /api/videos` | GET | List all uploaded videos. |

For this skill the source of truth for reference videos is the **local**
`motion_videos/` pool (downloaded from Drive); use `/api/videos/upload` only to
turn a chosen local file into a URL if you have no other upload mechanism.
