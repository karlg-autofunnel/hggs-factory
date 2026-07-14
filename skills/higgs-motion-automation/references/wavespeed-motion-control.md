# Wavespeed — Kling v3.0 Pro Motion Control

Model page: https://wavespeed.ai/docs/docs-api/kwaivgi/kwaivgi-kling-v3.0-pro-motion-control
Auth guide: https://wavespeed.ai/docs/docs-authentication

The model transfers the **motion** (camera moves + body/gesture movement) of a
driving `video` onto a character taken from an `image`.

## Auth

All requests use a Bearer key:

```
Authorization: Bearer $WAVESPEED_API_KEY
```

## Submit a job

`POST https://api.wavespeed.ai/api/v3/kwaivgi/kling-v3.0-pro/motion-control`

```bash
curl -X POST "https://api.wavespeed.ai/api/v3/kwaivgi/kling-v3.0-pro/motion-control" \
  -H "Authorization: Bearer $WAVESPEED_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "image": "https://.../image1.png",
    "video": "https://.../reference.mp4",
    "character_orientation": "image",
    "prompt": "Recreate the scene with this character. same camera movements and same character movements.",
    "negative_prompt": "warped, distorted, deformed, morphing, flickering, jitter, extra limbs",
    "keep_original_sound": true
  }'
```

### Input parameters

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `image` | string (public URL) | yes | Character reference. Also anchors the output aspect ratio — feed a 9:16 image for 9:16 output. |
| `video` | string (public URL) | yes | Driving video supplying camera + character motion. |
| `character_orientation` | `"image"` \| `"video"` | yes | Use **`image`**: the character identity/framing comes from the image while motion comes from the video. |
| `prompt` | string | no | Motion/scene guidance. This skill fixes it to the recreate-the-scene line. |
| `negative_prompt` | string | no | Keep short — suppress warping/distortion artifacts. |
| `keep_original_sound` | boolean | no | Retain the driving video's audio. This skill sets `true`. Default is on. |

**Duration / billing:** with `character_orientation=image`, max ~10s; with
`video`, up to ~30s. Minimum billing ~3s. Pricing ~$0.84 / 5s. (The reference
clips are short, so `image` orientation is the right fit.)

### Submit response (shape)

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": "<prediction_id>",
    "status": "created",
    "urls": { "get": "https://api.wavespeed.ai/api/v3/predictions/<prediction_id>/result" }
  }
}
```

## Poll for the result

`GET https://api.wavespeed.ai/api/v3/predictions/<prediction_id>/result`
(use `data.urls.get` from the submit response if present)

```bash
curl -H "Authorization: Bearer $WAVESPEED_API_KEY" \
  "https://api.wavespeed.ai/api/v3/predictions/<prediction_id>/result"
```

```json
{
  "code": 200,
  "data": {
    "id": "<prediction_id>",
    "status": "completed",
    "outputs": ["https://.../result.mp4"]
  }
}
```

- `status` progresses `created` → `processing` → `completed` (or `failed`).
- On `completed`, the finished video URL is `data.outputs[0]`.
- On `failed`, read `data.error` and surface it.

Poll every few seconds until terminal, then download `outputs[0]`.
`scripts/wavespeed_motion_control.py` implements this end to end. If any of these
paths/field names have drifted, re-check the live model page above — the endpoint
prefix `api.wavespeed.ai/api/v3/<provider>/<model>` and the
`predictions/<id>/result` poll pattern are the stable WaveSpeed v3 conventions.
