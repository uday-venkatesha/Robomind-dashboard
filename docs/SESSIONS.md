# Upload and evaluate sessions

Start the local services from the project root:

```sh
.venv/bin/python scripts/dev.py
```

Open http://127.0.0.1:5173 and choose **Evaluate session**. Upload a video (up to 100 MB, between 0.25 and 120 seconds), describe the intended task, and specify observable success criteria. Optionally attach a CSV with columns `t,x,y,z,gripper`: seconds from video start, XYZ in meters, gripper in native units. Video-only sessions do not acquire invented telemetry.

With OpenAI configured, evaluation starts automatically. Without a key, the video is saved as `awaiting_key`; you can watch it and save a human rating immediately. Add a key and restart the backend to automatically resume waiting sessions. A failed or interrupted session has a retry button. Completed sessions cannot be accidentally charged for another evaluation through that button.

## Configure AI once

1. Create a OpenAI API key in https://platform.openai.com/api-keys using the OpenAI account/project you intend to bill. Check access to `gpt-5.4-mini-2026-03-17` and the project's quota/billing settings.
2. Create a `.env` file at the repository root with `OPENAI_API_KEY=your-key`. `.env` is ignored by Git. Do not paste the key into chat, frontend code, or browser storage.
3. Click **Reload AI setup** in the dashboard after saving `.env`. It reads the key server-side and resumes waiting sessions without a restart. Alternatively, restart the backend. If using the combined launcher, stop it with Ctrl+C and rerun it. The dashboard checks configuration every three seconds. “Configured” means a key is present, not that the provider has accepted it; invalid keys and quota errors appear on the saved session.
4. Try one short recording first. Confirm the score and evidence before processing many videos. A first live OpenAI request has now verified connectivity and persistence; see docs/VALIDATION.md for its cost and scoring limitations.

The OpenAI Responses API uses `gpt-5.4-mini-2026-03-17`, with strict JSON outputs and server-side keys. The model receives timestamped JPEG frames, not a raw video upload. Requests set `store=false`. Token-cost estimates use $0.75/M input, $0.075/M cached input, and $4.50/M output; the $0.10 reservation per attempt and $25 cap are unchanged. Model documentation: https://developers.openai.com/api/docs/models/gpt-5.4-mini.

The existing shared inference ledger in `data/analysis-cache/budget.sqlite` enforces the $25 allocation across CLI and session analysis. The dashboard shows reported/uncertain reserved usage. Failed requests retain their reservation when billing is unknown. Rates are configured in `vision.py`; check current provider pricing before extended use. The key is kept server-side and never returned by the health endpoint.

## Score meaning

`performance_score` estimates **observable task achievement**, not probability of success:

| Score | Meaning |
|---|---|
| 0 | No intended goal achieved |
| 0.25 | Small progress |
| 0.5 | Partial achievement |
| 0.75 | Mostly achieved, an important criterion unmet |
| 1 | All explicit success criteria visibly met |

Intermediate scores are allowed. The AI must supply a rationale and evidence timestamps. If the task outcome cannot be assessed, its score is null. Video is sampled at 24 timestamps, so rapid events or occluded actions can be missed. Hypotheses are separate from observations. The model is not a calibrated robotics benchmark judge.

**Your rating** uses the same anchors but is stored independently. Saving an update appends history; 0 is a valid rating. Human scores are never passed to the AI. Existing dataset episodes also have a rating panel. These subjective ratings do not automatically become the independently reviewed binary labels used by the original benchmark pipeline.

## Persistence and APIs

Sessions live in `data/sessions/sessions.sqlite`. Each UUID directory contains the original upload, browser-compatible MP4, and optional CSV. Back up the whole `data/sessions` directory, plus `data/analysis-cache` for spend/cache history. Refreshing the page or restarting the service does not lose saved results. The service runs one worker, serializes evaluations, and marks in-flight jobs interrupted after a hard restart. Upload storage is capped around 1 GB; archive files and their database together rather than deleting random session directories.

- `GET /api/health`: setup and remaining inference allocation.
- `POST /api/config/reload`: reload the server-side `.env` and resume sessions waiting for a key. No key is accepted from or returned to the browser.
- `POST /api/sessions`: multipart video/task/criteria and optional telemetry; returns 202 with session ID.
- `GET /api/sessions` and `GET /api/sessions/{id}`: history and results.
- `GET /api/sessions/{id}/video`: playable MP4.
- `POST /api/sessions/{id}/retry`: retry failed, interrupted, or waiting sessions.
- `GET /api/sessions/{id}/export`: download full JSON record including rating history.
- `GET/POST /api/ratings/{session|episode}/{id}`: independent human rating history.

The frontend proxies `/api` to port 8000 during local development. It can still run as a read-only static demo without the service. Uploads cannot work on a static-only Hugging Face Space. A public upload deployment needs a hosted backend, persistent storage, authentication, and quotas; the current service intentionally binds to localhost and assumes one local user. No public upload deployment was attempted.

## What was missing before

| Previous gap | Resolution or remaining action |
|---|---|
| No upload API or persistent results | Added local service, SQLite records, and file storage |
| No in-dashboard numeric rating | Added independent 0–1 rating with history for uploads and dataset episodes |
| No task intent for failure recordings | New uploads require task and success criteria; original failure data still needs verified annotations |
| OpenAI key absent | Configure project `.env`, restart, and verify one short session |
| Too little reviewed data for a benchmark | Gather a diverse set, annotate it independently, freeze groups, then measure performance; not required for a single session |
| No human search relevance judgments | Still needed to report semantic search quality |
| Limited laptop storage | Pilot and upload caps are enforced; use external/persistent storage for expansion |
| No public hosting credentials | Local operation needs no hosting login; publishing a static demo requires an HF account, and public uploads require backend hosting |
| Browser connection unavailable | Component and media checks run locally; manually check layout and playback or connect the browser integration |

Tests use a mocked model provider and generated test clips; those are never presented as real AI results in the dashboard.
