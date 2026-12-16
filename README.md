# RoboMind Explorer

An evidence-first workspace for real robot demonstrations: search recordings, inspect synchronized video and telemetry, and evaluate failure detection without confusing source labels with AI predictions.

**Implemented:** a React application and reproducible Python pipeline, with a 20-episode real DROID pilot (10 source successes / 10 source failures), two camera views per episode, recorded state/action Parquet files, telemetry observations, semantic and keyword search, human annotation import, cached multimodal analysis, grouped evaluation, anomaly scoring, collection review, and a static deployment bundle.

**Not yet measured:** held-out AI performance or training improvement. Visual inference needs a OpenAI API key. The pilot needs human review and wider session coverage before benchmarking. The inspected failure release has no task instructions; those must be supplied from reliable annotations, not guessed. The pilot is a small convenience sample, not a representative dataset.

## Upload, score, and store your own sessions

Choose **Evaluate session** in the dashboard. Upload a video with a task and success criteria, optionally add telemetry, and save independent human ratings from 0 to 1. A local FastAPI service stores video, evaluation state, AI results, and rating history in SQLite/files.

```sh
.venv/bin/python scripts/dev.py
```

Set `OPENAI_API_KEY` in the project root `.env` and restart the backend for automatic AI evaluation. Without it, uploads and manual ratings still work; sessions wait for the key. See [session setup and scoring guide](docs/SESSIONS.md). The static demo remains read-only; public uploads need a persistent backend.

## Run the app

```sh
cd web
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Included `web/public/data` assets are real recordings with source attribution. Paid APIs are never called directly from the browser; uploaded-session evaluation is performed by the local backend. Semantic search downloads a small embedding model on first use; keyword search remains available if the model cannot load.

## Run the pipeline

Python 3.12 and Node 22+ are recommended. FFmpeg is supplied by `imageio-ffmpeg`.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock
pip install --no-build-isolation -e '.[dev]'
robomind ingest --count 20 --max-gb 2
robomind validate
robomind review --csv artifacts/review.csv
# Complete the worksheet using docs/ANNOTATION.md, then:
robomind review --csv artifacts/review.csv --apply
# Set OPENAI_API_KEY in your shell; never commit it.
robomind analyze --budget 25
# Requires reviewed labels and enough independent groups:
robomind evaluate --out artifacts/experiment-001
robomind export-demo
cd web
npm run embed
npm run build
```

Import only selected episodes with `robomind ingest --selection artifacts/selection.json --max-gb 20`. Selection entries contain `outcome` (`success` or `failure`) and `episode_index`. Select the benchmark across sessions, after task annotations are available. The default 20-episode importer intentionally minimizes shard downloads. Re-running uses cached files. Source revisions are pinned in `data/revisions.json`; imports preserve the original metadata and frame-level state/action data. Use a separate `--data` directory for a new dataset revision.

The current machine has limited free disk. The downloaded pilot stays below 2 GB. Do not increase the cap to 20 GB here without freeing space. Ingestion keeps a 2 GB free-space reserve and quarantines failed episodes in `data/quarantine.json`.

## What the application shows

- **Overview:** real collection size, recorded time, source outcome counts, and review coverage.
- **Demonstrations:** keyword or browser-local semantic search, task/outcome filters, two camera views, synchronized speed and gripper charts, and evidence seeking.
- **Collection review:** unreviewed episodes enter a review queue. Reviewed task groups are ordered by failures and successful-example coverage; CSV export supports the next collection session.
- **Evaluation:** computed held-out metrics only. Missing results stay unavailable. Source outcome labels are never presented as model predictions.

Visual explanations distinguish observed events from possible causes. Model confidence is an uncalibrated score. Statistical anomalies are unusualness signals, not proof of failure.

## Architecture

```mermaid
flowchart LR
  D[DROID pinned releases] --> I[Selective ingestion + validation]
  I --> P[Parquet state/actions + MP4 clips]
  P --> T[Telemetry features]
  P --> V[Cached visual analysis]
  H[Human review CSV] --> E[Grouped evaluation]
  T --> E
  V --> E
  V --> S[Search documents]
  I --> S
  S --> M[Pinned MiniLM embeddings]
  E --> X[Static export]
  M --> X
  X --> UI[React app + browser query embedding]
```

No production database is required for this collection size. Static JSON contracts are defined in `web/src/types.ts`; the strict visual output schema is generated from `pipeline/robomind/core.py`. Media and metadata are versioned separately from inference inputs. The model sees task instructions and sampled frames, never source outcome paths or review labels.

## Evaluation

See [annotation protocol](docs/ANNOTATION.md). Telemetry logistic regression, visual predictions, and combined logistic regression share a frozen group split. Preprocessing and Isolation Forest fit only training data; anomaly fitting uses successful training episodes. Thresholds use validation data. Reports include precision, recall, F1, PR-AUC, confusion matrices, coverage, and group-bootstrap F1 intervals. Session groups are a proxy until scene identities are independently audited.

```sh
pytest -q
cd web
npm test
npm run test:ui
npm run build
node scripts/evaluate-search.mjs ../artifacts/search-judgments.json
```

Search evaluation compares BM25 with MiniLM using manually judged pooled nDCG@5 and Hit@5. It rejects unjudged top-five results. No search quality score is claimed until those judgments exist. Synthetic data appears only in unit tests.

## Cost and reproducibility

The allocation is $25 inference, $10 hosting/storage contingency, $15 reserve. See docs/VALIDATION.md for recorded live validation usage. The visual adapter reserves $0.10 per request attempt in a transactional SQLite ledger, records actual reported token costs, retains reservations on uncertain failures, caches by model/prompt/input, and stops at the cap. Current configured GPT-5.4 mini rates are $0.75/M input, $0.075/M cached input, and $4.50/M output tokens; verify rates before an extended run. A provider billing alert is not a hard spending limit.

MiniLM model revision and pooling are shared between Node and browser inference. Dependency locks are included. Generated experiment reports and source manifests record the data used; avoid reusing an experiment directory after changing annotations.

## Publish

```sh
bash scripts/package-space.sh
```

This produces `artifacts/space`, including Hugging Face Static Space metadata. Create a **Static** Space and upload this directory's contents, or use the HF CLI after login. The bundle has no API keys or private source files. Publishing is not complete until a live URL has been verified. No Hugging Face credentials were available during implementation.

## Attribution

DROID: Khazatsky et al., *DROID: A Large-Scale In-the-Wild Robot Manipulation Dataset* (2024), https://droid-dataset.github.io/.

LeRobot conversions: https://huggingface.co/datasets/jnogga/droid_success and https://huggingface.co/datasets/jnogga/droid_failure, distributed under CC BY 4.0. This project resizes/extracts clips, creates thumbnails, and derives motion statistics. Original source IDs and revisions are attached to episodes. Code is MIT licensed; dataset/media retain their original license.

RoboMind Explorer is an independent portfolio project, not the separately published RoboMIND robotics dataset.
