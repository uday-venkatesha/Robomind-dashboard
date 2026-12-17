# RoboMind Explorer

**[Open the live RoboMind dashboard](https://robomind-explorer.vercel.app)**

The hosted dashboard is available for browsing the recorded collection. Cloud uploads and AI evaluation are pending backend deployment; run locally using the steps below to use those features.

## Run locally — quick start

**Local operation does not require Vercel, Railway, Docker, or a cloud deployment.** OpenAI is needed only for automatic visual evaluation. You can browse the included data, upload videos, and save human ratings without an API key. Semantic search downloads its embedding model on first use; keyword search works without that download.

If dependencies are already installed and the root `.env` already contains your OpenAI key:

```sh
cd /Users/udayvenkatesha/Projects/robomind-explorer
.venv/bin/python scripts/dev.py
```

Open **http://127.0.0.1:5173**, then select **Evaluate session**. Keep the terminal open. Press **Ctrl+C** to stop both services; saved sessions remain on disk.

On another machine, replace the directory above with your project checkout. For a fresh installation, follow the steps below.

## 1. Prerequisites

These commands use a macOS/Linux shell. On Windows, use WSL with the project and runtimes inside WSL.

| Requirement | Project setup |
| --- | --- |
| Python | **Python 3.12** for the supplied dependency lock |
| Node.js | **Node.js 24.x**, matching `web/package.json` |
| npm | Included with Node.js; use `npm ci` for the frontend lockfile |
| FFmpeg | Supplied by Python's `imageio-ffmpeg` dependency; no separate install is required for the standard setup |
| Network | Needed for initial dependency/model downloads, optional dataset ingestion, and OpenAI requests |
| Disk | Uploads require at least 300 MB free and stop around 1 GB of session storage; dataset ingestion also maintains a 2 GB free-space reserve |

Check the runtimes:

```sh
python3.12 --version
node --version
npm --version
```

If your Python 3.12 executable is named `python3`, substitute that for `python3.12`. Run commands from the project root unless another directory is shown. You do not need to download DROID again to use the included collection or evaluate your own uploads.

## 2. Install dependencies

From the directory containing this README:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-build-isolation -e '.[dev]'
cd web
npm ci
cd ..
```

The editable Python install provides the `robomind` pipeline CLI and `robomind-api` server command. Activate `.venv` in each new terminal that uses those commands, or use their full paths, such as `.venv/bin/robomind-api`.

## 3. Configure OpenAI

Create the root `.env` only if it does not already exist, preserving any key you have already saved:

```sh
test -f .env || cp .env.example .env
```

Open `.env` in your editor and set:

```dotenv
OPENAI_API_KEY=your_openai_api_key_here
```

Use an OpenAI project key with API billing/quota and access to the model configured in `pipeline/robomind/vision.py`: `gpt-5.4-mini-2026-03-17`. The project uses the OpenAI Responses API and does not require a Gemini key.

The backend reads the root `.env` at startup. If it is already running, save the file and click **Reload AI setup** in **Evaluate session**, or restart the backend. Sessions waiting for a key resume automatically. A configured key means it is present; a completed evaluation confirms that OpenAI accepted it.

Keep the key in the root `.env`, which Git ignores. Do not put it in `web/.env`, a `VITE_` variable, frontend code, or a public build. The backend sends sampled JPEG frames, task criteria, and optional telemetry summaries to OpenAI; requests use `store=false`.

Without a key, uploads are saved with status `awaiting_key`, and human ratings still work. No AI score is invented.

### Local configuration reference

Only `OPENAI_API_KEY` is needed for normal local AI evaluation. Leave the other settings unset unless you need to change their defaults.

| Setting | Default and use |
| --- | --- |
| `OPENAI_API_KEY` | Backend credential; optional for browsing and manual rating |
| `ROBOMIND_INFERENCE_CAP_USD` | `25`; cumulative cap for the session evaluator's spending ledger, not a per-upload allowance |
| `ROBOMIND_DATA_DIR` | Project-root `data/`; changes the API's session/cache location. Use an absolute path if overriding it |
| `ROBOMIND_ACCESS_PASSWORD` | Unset locally, so no sign-in is required on localhost. Set it to enable shared reviewer access |
| `ROBOMIND_SESSION_SECRET` | Set a random secret alongside an optional access password; use at least 32 characters |
| `ROBOMIND_ALLOWED_ORIGINS` | Localhost and `127.0.0.1` on ports 5173 and 8000; override for an intentional custom origin |
| `ROBOMIND_ENV` | Leave unset locally. `production` enables hosting checks and disables automatic `.env` loading |
| `VITE_API_BASE_URL` | Leave unset or empty locally so `/api` uses Vite's proxy to port 8000. This is a frontend setting, not a secret |

For optional local sign-in, add an access password of at least 16 characters and a session secret to the root `.env`, then restart the backend. Reviewers share one library. Sign-in tokens last 12 hours. Changing the password or session secret and restarting invalidates existing tokens.

Restart after changing storage, password, origin, or production settings; **Reload AI setup** is intended for key changes. The generated `.env.deployment` file is for hosting preparation and is not automatically loaded locally. If `VITE_API_BASE_URL` was previously set in `web/.env.local` or your shell, clear that setting and restart Vite to use the local API.

## 4. Start the dashboard and API

### Recommended: one terminal

From the project root:

```sh
.venv/bin/python scripts/dev.py
```

The launcher checks that both ports are free, starts the services, and stops them together with Ctrl+C.

| Service | Local URL |
| --- | --- |
| Dashboard | http://127.0.0.1:5173 |
| API health | http://127.0.0.1:8000/api/health |
| Interactive API documentation | http://127.0.0.1:8000/docs |

Both services bind to the local machine. The dashboard proxies `/api` to the backend. Run one backend process with one worker; SQLite and the evaluation queue are designed for that setup.

### Alternative: two terminals

Terminal 1, from the project root:

```sh
source .venv/bin/activate
robomind-api
```

Terminal 2, from the project root:

```sh
cd web
npm run dev
```

Do not run this and the combined launcher simultaneously. Running only `npm run dev` lets you browse the static collection, but uploads, session history, and rating persistence require the API.

### Verify startup

In another terminal:

```sh
curl --fail --silent --show-error http://127.0.0.1:8000/api/health
```

Look for `api_ready: true`, `provider: "openai"`, and `ai_configured: true` if you added a key. The response also reports the remaining budget and whether sign-in is required. It does not return the key. Previously queued or waiting sessions can resume when the backend starts.

## 5. Upload, evaluate, and rate a video

1. Open **Evaluate session**. Sign in if you enabled a password.
2. Choose an MP4, MOV, or WebM recording. Use a standard H.264 MP4 if decoding fails. Limits: **100 MB**, **0.25–120 seconds**.
3. Enter the task, for example: `Pick up the blue block and place it inside the drawer.`
4. Enter observable success criteria, for example: `The block ends inside the drawer and the drawer is fully closed.` Each text field accepts 3–600 characters.
5. Optionally attach telemetry CSV using the format below.
6. Click **Upload & auto-evaluate** when AI is configured, or **Upload & save session** without a key.
7. Wait for the result. The dashboard refreshes every three seconds. Evaluations run one at a time; at most five sessions can be queued or processing before new uploads are rejected.
8. Inspect the AI score, explanation, limitations, and timestamped evidence. Clicking evidence seeks the video to that time.
9. Adjust **Your performance rating**, add review notes, and click **Save human rating**. Every save appends history; zero is a valid rating.
10. Click **JSON** to download the session record with its result and human-rating history.

### Score meaning

| Score | Observable task achievement |
| --- | --- |
| 0 | No intended goal achieved |
| 0.25 | Small progress |
| 0.5 | Partial completion |
| 0.75 | Mostly complete, with an important criterion unmet |
| 1 | All explicit success criteria visibly met |
| `—` / `null` | No assessable AI score; inspect the session status and explanation |

Intermediate scores are allowed. AI scores estimate achievement, not calibrated success probability. Up to 24 sampled frames are evaluated, so occlusion or events between frames may limit the assessment. Observations and possible explanations are stored separately.

Human ratings are independent and never sent to the AI evaluator. Dataset episode detail views also have a rating panel. These ratings do not automatically become the independently reviewed success/failure labels used by the benchmark pipeline.

### Optional telemetry CSV

Use UTF-8 CSV, at most **1 MB**, with **2–20,000 rows** and these columns:

```csv
t,x,y,z,gripper
0.0,0.10,0.20,0.30,0.0
0.5,0.12,0.20,0.28,0.0
1.0,0.15,0.21,0.25,1.0
```

`t` is seconds from video start and must strictly increase within the video's duration. Positions are in meters; `gripper` uses the source's native numeric units. All measurements must be finite. These example rows illustrate the format, not real demonstration measurements. Without CSV, evaluation uses video only and does not invent sensor readings.

### Session states and recovery

| State | Meaning and next step |
| --- | --- |
| `queued` / `processing` | Saved and waiting for, or undergoing, evaluation |
| `awaiting_key` | Add the key and use **Reload AI setup** or restart |
| `completed` | Result saved, including an unknown outcome when evidence is insufficient |
| `failed` | Read the saved error, fix its cause, then use **Retry evaluation** if applicable |
| `interrupted` | Processing stopped during a restart; use **Retry evaluation** |

Completed sessions cannot be rescored through the retry button. Invalid video or telemetry may require a corrected new upload. Prefer stopping after active evaluations finish; a forced stop can leave an interrupted job and an uncertain billed request in the ledger.

## 6. Saved files, backups, and cost controls

Default local paths:

| Path | Contents |
| --- | --- |
| `.env` | Backend configuration and OpenAI key; ignored by Git |
| `data/sessions/sessions.sqlite` | Session metadata, AI results, and human-rating history |
| `data/sessions/<session-id>/original` | Original uploaded video |
| `data/sessions/<session-id>/video.mp4` | Normalized video for playback/analysis |
| `data/sessions/<session-id>/telemetry.csv` | Optional uploaded telemetry |
| `data/analysis-cache/` | Cached assessments and `budget.sqlite` spending ledger |
| `data/episodes/`, `data/manifest.json`, `data/revisions.json` | Optional raw-pipeline records and pinned source metadata |
| `data/model-cache/` | Embedding model cache used by Node scripts |
| `web/public/data/` | Public DROID manifest, clips, thumbnails, and embeddings |
| `artifacts/` | Review worksheets, experiment reports, and deployment artifacts |

Page refreshes and service restarts preserve sessions and ratings. Private uploads are not automatically copied into the public collection. Raw pipeline data and uploaded-session records are separate.

For a backup, stop the API and copy **both** `data/sessions/` and `data/analysis-cache/` to your backup location. If using `ROBOMIND_DATA_DIR`, copy the corresponding directories there. Keep the database and its videos together. There is no in-dashboard archive/delete workflow yet; do not remove random session directories or the spending ledger to make space. To move storage, stop the backend, copy both directories into a larger data root, set its absolute path in `ROBOMIND_DATA_DIR`, and restart.

The session evaluator defaults to a **$25 cumulative inference cap**. Each request attempt reserves $0.10, then records reported token cost when available. Unknown billed failures retain their reservation; cached assessments avoid repeat requests. Spending persists across restarts. This cap does not control hosting charges or other applications using the key.

The original $50 project allocation is $25 inference, $10 hosting/storage contingency, and $15 reserve. Token rates are configured in `pipeline/robomind/vision.py`; check provider pricing before extended use. The first recorded live evaluation cost an estimated $0.005649 and validated connectivity/persistence, not benchmark accuracy. See [validation notes](docs/VALIDATION.md).

## 7. Troubleshooting

| Problem | What to check or do |
| --- | --- |
| Python/Node command missing or unsupported version | Install/select Python 3.12 and Node 24.x, then reopen the terminal. Create `.venv` with the intended Python interpreter |
| `robomind-api: command not found` / `No module named robomind` | Activate `.venv` and complete step 2's editable install. The full server path is `.venv/bin/robomind-api` |
| Dependency installation fails | Check registry network access and retry the failed command. Install Python packages through `.venv`; run `npm ci` inside `web` |
| Port 5173 or 8000 already in use | Reuse the running app or stop its terminal with Ctrl+C. The launcher intentionally refuses to start another copy |
| **Local backend is offline** | Start the API, inspect its terminal errors, and check `/api/health`. Clear `VITE_API_BASE_URL` for local development |
| **Waiting for AI key** | Save `OPENAI_API_KEY` in the root `.env` and click **Reload AI setup**. A key only in `web/.env` is not read by the API |
| Key changes seem ignored after restart | An exported shell `OPENAI_API_KEY` takes precedence at startup. Unset a stale shell variable before restarting, or use **Reload AI setup** to override it from the file |
| OpenAI 401 / 403 / 429 | Read the session error. Check the key, model/project permissions, billing/quota, or rate limit respectively, then retry when resolved |
| OpenAI connection failure | Restore access to OpenAI and retry. The error and uploaded video remain saved |
| **Inference budget exhausted** | Check the health response and ledger. More evaluations need an intentional budget change; preserve previous spending records |
| Video decode error | Upload a readable H.264 MP4 within size/duration limits. Invalid video receives no fabricated score |
| CSV validation error | Check required columns, finite numbers, row count, units, and increasing timestamps within video duration |
| HTTP 507 / storage limit | Free unrelated space or move the full session/cache directories. Uploads reserve 300 MB free and session storage is capped around 1 GB |
| HTTP 429 for queued sessions | Wait for evaluations to finish before adding more. This is separate from OpenAI's rate limit |
| Sign-in appears unexpectedly | Check `ROBOMIND_ACCESS_PASSWORD` in `.env` and the shell. Use that password, or remove it and restart for the default localhost-only workflow |
| **Dashboard origin not allowed** | Use `http://127.0.0.1:5173` or `http://localhost:5173`. A custom port/origin needs an explicit backend origin setting and restart |
| Production configuration error locally | Leave `ROBOMIND_ENV` unset. Do not load `.env.deployment` as the local environment; production mode requires hosting-specific configuration |
| Semantic model cannot load | Allow the first embedding-model download and retry. Keyword search remains available; semantic search uses no OpenAI key |
| **Unable to load collection** / missing sample videos | Check `web/public/data/manifest.json` and its media. Restore those assets or regenerate them with the optional pipeline below |
| **Benchmark pending human review** | Expected for the pilot; independently reviewed labels and enough session groups are required |

Inspect occupied ports on macOS/Linux without stopping anything:

```sh
lsof -nP -iTCP:5173 -sTCP:LISTEN
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

Vercel or Railway deployment/sign-in failures do not block local operation. Dependency downloads, semantic-model downloads, dataset ingestion, and OpenAI inference need access to their respective services.

## 8. Tests and production-build preview

From the project root after installing dependencies:

```sh
source .venv/bin/activate
python -m pytest -q
python scripts/verify_media.py
cd web
npm test
npm run test:ui
npm run build
cd ..
```

Python tests cover the pipeline, session persistence, ratings, OpenAI request handling, and access controls. UI tests cover dashboard interactions and uploads. `npm test` runs search unit tests. Provider tests use mocked requests and do not perform paid evaluations. `verify_media.py` decodes every exported clip and checks alignment with telemetry. Build output goes to `web/dist`.

To preview the production build, stop the development frontend, keep the API running separately on port 8000, and use port 5173 to match its allowed local origin:

```sh
cd web
npm run build
npm run preview -- --port 5173 --strictPort
```

Open http://127.0.0.1:5173. Vite preview inherits the `/api` proxy. A generic static file server hosting `web/dist` does not provide that proxy or the evaluation backend.

## 9. Optional: reproduce the dataset and benchmark pipeline

These steps expand the public collection or measure AI performance. They are not required for normal dashboard/uploads. Start from the project root with `.venv` activated.

### Ingest and review

```sh
robomind ingest --count 20 --max-gb 2
robomind validate
robomind review --csv artifacts/review.csv
```

Ingestion downloads real public DROID data, reuses cached files, pins source revisions in `data/revisions.json`, and retains original metadata/state/action data. Failed episodes are recorded in `data/quarantine.json`. Keep the 2 GB download cap for the pilot, plus the 2 GB free-space reserve. Exported demo data is about 13 MB; raw data and model caches are larger.

Complete the worksheet following the [annotation protocol](docs/ANNOTATION.md), then apply it:

```sh
robomind review --csv artifacts/review.csv --apply
```

The inspected failure release has missing task instructions. Obtain reliable annotations rather than guessing intent; uncertain outcomes remain unknown. Exporting a worksheet again overwrites that CSV, so preserve completed annotations.

### Paid visual analysis

Unlike the API, the `robomind` CLI does **not** automatically read `.env`. Load the root file for the child process without putting a key in the command text:

```sh
python - <<'PYTHON'
import subprocess
from dotenv import load_dotenv

load_dotenv('.env', override=True)
subprocess.run(['.venv/bin/robomind', 'analyze', '--budget', '25'], check=True)
PYTHON
```

This is a paid step. Episodes without task intent are skipped. With default storage, CLI analysis and uploaded-session evaluation share `data/analysis-cache/budget.sqlite`. The CLI caps `--budget` at $25; the API's `ROBOMIND_INFERENCE_CAP_USD` setting does not change that CLI argument.

### Evaluate and refresh the dashboard data

```sh
robomind evaluate --out artifacts/experiment-001
robomind export-demo --experiment artifacts/experiment-001
cd web
npm run embed
npm run build
cd ..
```

Evaluation requires at least **30 reviewed episodes across five session groups**; the 20-episode pilot is insufficient. A research benchmark needs a larger, independently annotated sample. You can still run `robomind export-demo` and `npm run embed` without a completed evaluation; benchmark fields remain pending. Rebuild embeddings after changing exported task descriptions or analyses.

Telemetry logistic regression, visual predictions, and combined logistic regression share a frozen group split. Preprocessing and anomaly fitting use training data; thresholds use validation data. Reports include precision, recall, F1, PR-AUC, confusion matrices, coverage, and group-bootstrap F1 intervals. Session grouping is a proxy until scene identities are audited. Use a new experiment directory after changing data/annotations; do not revise a held-out split after inspecting test results.

To select episodes, create `artifacts/selection.json` as a list of entries such as `{"outcome":"success","episode_index":0}`, then run `robomind ingest --selection artifacts/selection.json --max-gb 2`. Increase the cap only when space permits. For a separate dataset, the global option precedes the subcommand: `robomind --data /absolute/path/to/dataset ingest --count 20 --max-gb 2`. `ROBOMIND_DATA_DIR` configures the API; the CLI uses `--data`. Separate data roots also have separate spending ledgers.

### Measure search quality

Create independent human relevance judgments using [docs/ANNOTATION.md](docs/ANNOTATION.md) and the JSON format in `web/scripts/evaluate-search.mjs`. From `web`:

```sh
node scripts/evaluate-search.mjs ../artifacts/search-judgments.json
```

This compares BM25 and MiniLM using pooled nDCG@5 and Hit@5 and writes `artifacts/search-evaluation.json`. Every returned top-five result needs a relevance judgment. No quality score is claimed before those judgments exist. Synthetic data is used only in tests.

## About the project

A robotics data workspace for searching real demonstrations, inspecting video and telemetry, uploading robot sessions, and saving independent AI and human performance scores from 0 to 1.

The included DROID pilot contains **20 real episodes** (10 source successes and 10 source failures), with two camera views per episode. The app supports keyword and semantic search, timestamped evidence, human review, anomaly analysis, and a grouped evaluation pipeline. Uploaded videos and results are stored locally in SQLite and files.

Held-out AI accuracy and training improvement have not yet been established. A saved AI score is an assessment of one session, not a benchmark result. The pilot is a small convenience sample; source outcome labels, reviewed labels, and model predictions remain separate.

## Architecture

```mermaid
flowchart LR
  D[DROID recorded data] --> I[Selective ingestion and validation]
  I --> P[Parquet states/actions and MP4 clips]
  P --> T[Telemetry features]
  P --> V[Cached OpenAI analysis]
  H[Independent human review] --> E[Grouped evaluation]
  T --> E
  V --> E
  I --> X[Public collection export and embeddings]
  E --> X
  V --> X
  X --> UI[React dashboard]
  UI --> API[Local FastAPI service]
  API --> O[OpenAI session evaluation]
  API --> S[SQLite and uploaded video files]
  O --> S
```

Static JSON contracts are in `web/src/types.ts`; visual-output schemas are in `pipeline/robomind/core.py` and `pipeline/robomind/sessions.py`. Browser and offline embeddings share the pinned MiniLM revision/pooling configuration. Visual prompts receive tasks and sampled frames, not source outcome labels or human ratings. Statistical anomalies indicate unusual behavior, not proof of failure.

## Deployment and further documentation

Local setup is complete when the dashboard and API run on ports 5173 and 8000. For Vercel/Railway hosting, see [deployment configuration](docs/DEPLOYMENT.md) and [the last deployment status](docs/DEPLOYMENT_STATUS.md). Configuration files alone do not establish that a live deployment succeeded.

- [Complete project, tools, and architecture guide](docs/PROJECT_GUIDE.md)
- [Session API and scoring details](docs/SESSIONS.md)
- [Annotation and evaluation protocol](docs/ANNOTATION.md)
- [Recorded validation and first live OpenAI result](docs/VALIDATION.md)

For a static portfolio bundle, run `bash scripts/package-space.sh` from the project root. It creates `artifacts/space` for a Hugging Face Static Space. A static bundle alone cannot host uploads or store new evaluations; those require the API and persistent storage.

## Attribution

DROID: Khazatsky et al., *DROID: A Large-Scale In-the-Wild Robot Manipulation Dataset* (2024), https://droid-dataset.github.io/.

LeRobot conversions: https://huggingface.co/datasets/jnogga/droid_success and https://huggingface.co/datasets/jnogga/droid_failure, distributed under CC BY 4.0. This project resizes/extracts clips, creates thumbnails, and derives motion statistics. Original source IDs and revisions are attached to episodes. Code is MIT licensed; dataset/media retain their original license.

RoboMind Explorer is an independent portfolio project, not the separately published RoboMIND robotics dataset.
