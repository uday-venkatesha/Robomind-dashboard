# RoboMind Explorer: project and architecture guide

**[Open the dashboard](https://robomind-explorer.vercel.app)** · **[Run locally](../README.md)**

This guide explains the implementation in this repository: what the product does, what each major tool contributes, how data moves through the system, and where its current limits are. Deployment statements reflect the last recorded verification on **December 16, 2026**; see [deployment status](DEPLOYMENT_STATUS.md) for the handoff.

## 1. What the project is

RoboMind helps someone inspect recorded robot demonstrations and decide which recordings deserve closer review. A demonstration contains a task, video, and sometimes recorded robot state and actions. The platform connects those recordings to searchable descriptions, motion statistics, AI assessments, and human reviews.

For example, a reviewer can upload a recording of a robot placing an object in a drawer, describe what success looks like, receive an AI assessment with video timestamps, and save their own independent rating. For a collection of demonstrations, they can search tasks, inspect telemetry, review failure patterns, and eventually measure failure-detection performance against independently reviewed labels.

The project has two connected workflows:

| Workflow | Purpose | Main inputs | Main outputs |
| --- | --- | --- | --- |
| **Public collection pipeline** | Prepare, search, and benchmark a recorded dataset | DROID video, Parquet state/actions, source metadata, reviewed labels | Episode records, public clips, search embeddings, optional experiment reports |
| **Uploaded-session evaluation** | Evaluate a new video and preserve the review | Video, task, success criteria, optional telemetry CSV | AI task-achievement score, evidence, human ratings, saved session, JSON export |

These workflows share visual-analysis code and, with default settings, the inference cache and spending ledger. Their records are separate. An uploaded session is not automatically added to the public dataset, search index, or benchmark.

### Current scope

- The public dashboard and its 20-episode DROID collection are deployed on Vercel.
- Local uploads, OpenAI evaluation, manual ratings, video playback, persistence, and export are implemented.
- Railway backend configuration is prepared, but the hosted evaluation API and persistent volume are not deployed in the recorded status. Cloud uploads therefore remain unavailable.
- Benchmark and search-evaluation code exists, but valid held-out quality measurements still require more human-reviewed data.
- The current workflow uses explicit application steps and a background worker. It does not contain an autonomous agent that plans experiments, calls arbitrary tools, or controls a robot.

## 2. Key concepts

| Term | Meaning here |
| --- | --- |
| **Episode** | One demonstration imported from the public dataset, with a stable dataset ID and provenance |
| **Uploaded session** | One user upload, identified by a generated UUID and stored by the API |
| **Task** | What the robot was intended to do |
| **Success criteria** | Observable conditions that establish completion, supplied for new uploads |
| **Telemetry** | Recorded numeric measurements over time, such as position and gripper state |
| **Action** | A recorded robot command; the public data can include commanded positions alongside observed positions |
| **Trajectory** | A sequence of positions over time; used to calculate movement statistics |
| **Evidence** | An observation associated with a camera and a sampled timestamp |
| **Hypothesis** | A possible explanation that is not established by the available evidence |
| **Source label** | The original dataset's success/failure metadata |
| **Reviewed label** | A success/failure/unknown outcome supplied through independent annotation for benchmarking |
| **Human rating** | A separate 0–1 achievement assessment saved through the dashboard |
| **Embedding** | A numeric representation of text used to rank semantically related demonstrations |

Keeping source labels, reviewed labels, human ratings, and AI outputs separate prevents an attractive interface from presenting metadata as measured model performance.

## 3. Overall architecture

```mermaid
flowchart TB
  subgraph Batch["Public collection pipeline"]
    D["DROID recordings on Hugging Face"] --> I["Python ingestion and validation"]
    I --> E["Episode JSON, Parquet, and extracted clips"]
    E --> F["Telemetry features"]
    E --> V["Optional OpenAI visual analysis"]
    H["Independent annotation CSV"] --> B["Grouped benchmark evaluation"]
    F --> B
    V --> B
    E --> X["Public manifest and media export"]
    V --> X
    B --> X
    X --> M["Offline MiniLM embeddings"]
  end

  subgraph App["Dashboard and uploaded sessions"]
    X --> UI["React dashboard"]
    M --> UI
    UI --> Q["Browser worker: query embedding and ranking"]
    UI --> API["FastAPI session API"]
    API --> W["One background evaluation worker"]
    W --> FF["FFmpeg decoding and frame sampling"]
    FF --> O["OpenAI Responses API"]
    W --> DB["SQLite results and video files"]
    O --> W
    API --> DB
  end

  V --> C["Visual-analysis cache and spending ledger"]
  W --> C
```

The public dashboard reads precomputed JSON and media directly. It does not need a database request to show the collection. Uploads and ratings use the API because they create private, persistent records and may trigger paid inference.

SQLite holds session records; video files stay on disk. Search vectors are a public JSON file, not rows in SQLite. There is no vector database, Redis queue, object-storage integration, or separate inference server in the current implementation.

## 4. What each tool does

### Dashboard and search tools

| Tool | What it does in RoboMind | Where it runs |
| --- | --- | --- |
| **React / React DOM** | Renders pages, manages selection/forms, refreshes session state, and mounts the UI | Browser |
| **TypeScript** | Checks frontend data shapes and component interfaces during development/build | Development and build |
| **Vite** | Serves the development UI, proxies `/api` locally, bundles production assets, and builds the search worker | Development and build |
| **Tailwind CSS / application CSS** | Provides styling utilities and the dashboard's custom layout, panels, typography, and responsive styles | Build and browser |
| **Recharts** | Draws motion/gripper charts; chart interaction and playback time connect telemetry to video | Browser |
| **Lucide React** | Supplies interface icons such as upload, search, refresh, and export | Browser |
| **Transformers.js** | Loads and executes the text-embedding model for corpus and query embeddings | Node.js and browser worker |
| **MiniLM (`Xenova/all-MiniLM-L6-v2`)** | Converts task/analysis text and a query into comparable vectors | Node.js and browser worker |
| **ONNX/WebAssembly inference runtime** | Executes the packaged embedding model through Transformers.js; it is a dependency, not a separate application service | Browser/Node runtime |
| **Web Worker** | Runs query embedding work separately from the main UI thread | Browser |
| **BM25 implementation** | Ranks documents using query-word frequency, word rarity, and document length | Browser and evaluation script |
| **Cosine similarity** | Compares a query embedding with each stored episode embedding | Browser and evaluation script |
| **HTML video element** | Plays recordings and supports seeking to evidence timestamps | Browser |
| **Fetch / FormData / sessionStorage** | Calls the API, sends multipart uploads, and holds an optional sign-in token for the browser session | Browser |

MiniLM is an embedding model, not the model that judges robot performance. OpenAI performs visual assessment. Semantic search does not make an OpenAI request.

### API, data, and AI tools

| Tool | What it does in RoboMind | Main code |
| --- | --- | --- |
| **Python** | Implements ingestion, telemetry calculations, evaluation, video processing, and the API | `pipeline/robomind/` |
| **FastAPI** | Defines HTTP routes for uploads, health, sessions, ratings, retries, exports, and sign-in | `sessions.py` |
| **Uvicorn** | Runs the FastAPI application as an HTTP server | `sessions.py`, `scripts/dev.py` |
| **Starlette** | Supplies underlying request/middleware and file-response behavior, including ranged video responses | Through FastAPI |
| **python-multipart** | Parses uploaded video/CSV files and form fields | Upload endpoint |
| **Pydantic** | Validates request/response fields and AI-output schemas; enforces score bounds and unknown-outcome abstention | `core.py`, `sessions.py` |
| **python-dotenv** | Reads local backend configuration from the root `.env` | `sessions.py` |
| **Requests** | Downloads dataset files and calls OpenAI over HTTP; the application does not use the OpenAI Python SDK | `ingest.py`, `vision.py` |
| **OpenAI Responses API** | Assesses timestamped images against task intent and returns structured observations and scores | `vision.py` |
| **GPT-5.4 mini snapshot** | The configured vision-capable evaluator: `gpt-5.4-mini-2026-03-17` | `vision.py` |
| **FFmpeg via imageio-ffmpeg** | Reads video metadata, extracts clips/thumbnails, converts uploads to MP4, and samples JPEG frames | `ingest.py`, `sessions.py`, `vision.py` |
| **NumPy** | Computes numeric features, sampling positions, arrays, and evaluation statistics | Data/ML modules |
| **pandas** | Reads and filters episode metadata/state/action tables and writes per-episode tables | `ingest.py` |
| **PyArrow / Parquet** | Provides columnar storage and the Parquet engine used for source and episode tables | Through pandas |
| **scikit-learn** | Provides grouped splits, preprocessing, logistic-regression baselines, Isolation Forest, and metrics | `evaluation.py` |
| **SQLite (`sqlite3`)** | Stores session/rating records and maintains transactional inference-spending reservations | `sessions.py`, `vision.py` |
| **ThreadPoolExecutor** | Runs one evaluation job at a time outside the HTTP upload handler | `sessions.py` |
| **hashlib / hmac / base64** | Creates input fingerprints, signed access tokens, and image payload encodings | Core, access, session, and vision modules |
| **Python standard library** | Handles CSV/JSON, filesystem paths, subprocesses, timestamps, UUIDs, locks, and CLI arguments | Throughout the backend |

These tools have different responsibilities. FastAPI transports data; FFmpeg prepares video; OpenAI interprets images; Pydantic checks structure; SQLite preserves results. A valid JSON response is not itself evidence that the AI's interpretation is correct.

### Development, testing, and hosting tools

| Tool | Role |
| --- | --- |
| **Python virtual environment / pip / setuptools** | Isolates dependencies, installs the locked environment, and exposes the editable `robomind` and `robomind-api` commands |
| **Node.js / npm** | Runs Vite, embedding generation, frontend tests, and dependency installation |
| **pytest** | Runs backend, pipeline, access-control, and model-adapter tests |
| **FastAPI TestClient / HTTPX** | Exercises API endpoints in tests without deploying the API |
| **Vitest / React Testing Library / jsdom** | Tests rendered UI interactions and requests in a simulated browser environment |
| **Node test runner** | Runs the BM25/cosine/search-input unit tests |
| **Git / GitHub** | Tracks source and hosts the repository; the Vercel project is connected to the GitHub repository |
| **GitHub Actions** | Defines automated Python tests and frontend test/build jobs on pushes and pull requests |
| **Vercel** | Hosts the built static dashboard and public dataset assets |
| **Railway** | Planned host for the persistent Python API and volume; provisioning remains pending in the recorded status |
| **Docker** | Packages the backend runtime, minimal API dependencies, Python source, and public manifest for Railway |
| **Vercel/Railway CLIs** | Authenticate and manage deployment; they are not required for running locally |
| **Hugging Face dataset hosting** | Supplies the recorded public dataset and the downloadable embedding model |
| **Hugging Face Static Spaces** | An optional destination for the static portfolio bundle |

Runtime detail: the frontend declares Node 24.x and local instructions use Python 3.12. The current GitHub Actions web job still selects Node 22; aligning that job with the frontend runtime is a maintenance item. A workflow file describes intended checks, not proof that a particular remote CI run succeeded.

## 5. Public data: from DROID to the dashboard

The pilot imports 10 source successes and 10 source failures from the `jnogga/droid_success` and `jnogga/droid_failure` LeRobot conversions on Hugging Face. Each episode has `left_external` and `wrist` camera clips. This balanced, deterministic selection is convenient for development and does not estimate the natural failure rate of the underlying dataset.

The ingestion process in [ingest.py](../pipeline/robomind/ingest.py) works as follows:

1. **Pin source revisions.** Record the dataset commit IDs in `data/revisions.json` so subsequent downloads use those versions.
2. **Read episode metadata.** Select the small pilot or explicit episode IDs from a selection file.
3. **Download required shards.** Cache source files, enforce a byte budget, and preserve free disk space.
4. **Extract episode rows.** Filter Parquet tables by episode index and compare the number of rows with source metadata.
5. **Normalize timestamps and telemetry.** Shift time to start at zero, preserve recorded positions/gripper values, calculate speed from position changes, and calculate action-position differences when available.
6. **Prepare the two camera clips.** Extract the appropriate time interval, resize, encode H.264 MP4, and generate thumbnails.
7. **Attach provenance.** Keep source revision/URL, original UUID, source label, task availability, and a recording-group proxy.
8. **Validate and save.** Check finite values, increasing timestamps, and time boundaries. Save episode JSON and Parquet. Record failed imports in `data/quarantine.json`.

The imported `source_label` remains unchanged. A new episode starts with `label: unknown` and `reviewed: false`. Missing task instructions are marked unavailable instead of being guessed from the outcome.

`robomind export-demo` combines episode records, collection-review suggestions, and any completed experiment results into `web/public/data/manifest.json`. It copies public clips/thumbnails and writes the visual-analysis schema. `npm run embed` then builds search vectors from the exported text.

The raw `data/manifest.json` is a pipeline index of episode IDs. The public `web/public/data/manifest.json` is a dashboard-ready document containing the episode records themselves. They serve different purposes.

## 6. Uploaded session: the complete request lifecycle

```mermaid
sequenceDiagram
  actor Reviewer
  participant UI as React dashboard
  participant API as FastAPI
  participant Store as SQLite and files
  participant Worker as Evaluation worker
  participant AI as OpenAI

  Reviewer->>UI: Choose video, task, criteria, optional CSV
  UI->>API: POST /api/sessions
  API->>API: Check access, fields, queue, size, storage
  API->>Store: Save original files and queued session
  API->>Worker: Submit session ID
  API-->>UI: 202 Accepted with session record
  Worker->>Store: Set processing
  Worker->>Worker: Decode video and summarize optional telemetry
  alt OpenAI key missing
    Worker->>Store: Save awaiting_key state
  else Key available
    Worker->>Worker: Check cache, prepare sampled frames
    opt No matching cached assessment
      Worker->>Store: Reserve inference spending
      Worker->>AI: Task, criteria, images, structured-output schema
      AI-->>Worker: Assessment and token usage
      Worker->>Worker: Validate output and evidence references
    end
    Worker->>Store: Save completed result or explicit error
  end
  loop While session page is open
    UI->>API: Poll health and session history
    API-->>UI: Current state, results, ratings, media links
  end
  Reviewer->>UI: Enter an independent human rating
  UI->>API: POST /api/ratings/session/{id}
  API->>Store: Append rating history
  API-->>UI: Updated rating history
```

The request returns after acceptance rather than keeping the HTTP upload open for the entire AI evaluation. The worker may already be processing by the time the browser receives that response. The UI polls every three seconds; it does not use WebSockets.

### Input and execution limits

- Video: at most 100 MB and 0.25–120 seconds; actual decoding establishes whether the content is readable.
- Task and criteria: required, each 3–600 characters.
- Optional CSV: at most 1 MB, 2–20,000 rows, with `t,x,y,z,gripper` columns.
- CSV timestamps: increasing seconds from video start, within the video duration. Positions are meters; gripper values retain their native units.
- Queue admission: new uploads are refused when five sessions are queued or processing.
- Storage: uploads require at least 300 MB free and stop around 1 GB of session storage.

FFmpeg normalizes an upload to a browser-playable MP4, removes audio, and bounds its width to at most 640 pixels. The original is retained. No speech/audio analysis is performed. Video-only uploads do not receive invented force, position, or other sensor readings.

### State and restart behavior

| Stored status | Meaning |
| --- | --- |
| `queued` | Upload accepted; waiting for the worker |
| `processing` | Decoding, preparing evidence, or running analysis |
| `awaiting_key` | Video saved, but OpenAI is not configured |
| `completed` | Assessment saved; its outcome may still be unknown |
| `failed` | Processing or evaluation failed; an error is saved without a fabricated score |
| `interrupted` | A prior processing job was interrupted by a restart |

At startup, queued jobs are submitted again and waiting jobs resume if a key is available. Jobs left in `processing` become `interrupted` for explicit retry. The retry endpoint accepts failed, interrupted, or waiting sessions and refuses completed/running sessions.

This is one in-process worker with persisted job state, not a distributed durable job queue. Multiple replicas or Uvicorn workers could independently schedule the same records; deployment is intentionally configured for one instance.

## 7. How the OpenAI evaluator works

The reusable adapter is [vision.py](../pipeline/robomind/vision.py). Public episodes use the base `Analysis` schema. Uploaded sessions add a task-achievement rubric through `SessionAnalysis` in [sessions.py](../pipeline/robomind/sessions.py).

The adapter:

1. Checks for a key and bounds the combined task text.
2. Builds a request fingerprint and returns a matching cached assessment when present.
3. Selects up to 24 frame positions per camera, for at most two cameras. An uploaded session currently has one camera; a public episode can supply two.
4. Extracts timestamped JPEGs bounded to 512 × 512 while preserving aspect ratio. Frame-index-based sampling avoids seeking beyond a rounded container duration.
5. Sends task text and labeled images to the configured OpenAI snapshot through `POST /v1/responses`.
6. Requests strict JSON matching the Pydantic-derived schema, with `store=false` and a bounded output length.
7. Reserves spending for each attempt; selected rate-limit/server errors can retry up to three attempts with delays.
8. Rejects incomplete/refused responses, validates the JSON, and checks that every cited camera/timestamp corresponds to a supplied frame.
9. Saves the validated assessment with model, prompt version, usage, estimated cost, elapsed time, and input fingerprint.

Prompts ask the model to treat instructions inside uploaded content as untrusted data, separate observations from hypotheses, and abstain when evidence is insufficient. Human ratings and source outcome labels are not supplied as answers to imitate.

Evidence-reference validation can reject an invented timestamp. It cannot establish that the observation at a valid timestamp is factually correct. Human evidence audits remain necessary.

### Output fields and their meanings

| Field | Meaning |
| --- | --- |
| `outcome` | `success`, `failure`, or `unknown` |
| `performance_score` | Uploaded-session estimate of achievement, 0–1 or null |
| `score_reason` | Explanation of the achievement score |
| `failure_score` | Separate uncalibrated estimate of failure, 0–1 or null |
| `summary` | Short description of the assessment |
| `evidence` | Camera, timestamp, and observation records |
| `hypotheses` | Possible explanations, kept separate from observations |
| `limitations` | Uploaded-session assessment limits, such as occlusion or sparse frames |
| Model/usage/provenance fields | Which inference produced the record and its recorded resource use |

The performance rubric is 0 for no intended goal achieved, 0.25 for small progress, 0.5 for partial achievement, 0.75 for mostly complete, and 1 for all explicit criteria visibly met. Intermediate values are allowed. An unknown uploaded-session outcome must have a null performance score.

`performance_score` is not an accuracy metric and is not defined as `1 - failure_score`. Anomaly scores are a third, different quantity and are not restricted to the achievement rubric. Human ratings are a fourth independent record.

### Example without inventing a result

For a drawer task, the input might require both placing an object inside and closing the drawer. The evaluator can cite sampled views relevant to each criterion and explain uncertainty when the object is occluded. The actual score must come from the saved response; the application does not insert an illustrative score when inference has not run. A reviewer can disagree and save their own rating without changing the AI output.

## 8. Natural-language search

Search operates on the exported public collection's **text descriptions**, not directly on every video frame. [search.mjs](../web/src/search.mjs) constructs a document from:

- Task text.
- AI summary, when available.
- AI evidence observations, when available.

Source labels, human ratings, reviewer notes, and file paths are not search-document fields. Unanalyzed episodes mainly depend on task text, so missing task intent limits retrieval quality.

### Keyword search

BM25 tokenizes text and gives higher weight to informative query words. It accounts for repeated words and document length. Keyword results are available immediately and remain the fallback when semantic inference or the index fails.

### Semantic search

```mermaid
flowchart LR
  T["Exported task and analysis text"] --> N["Node embedding script"]
  N --> E["embeddings.json"]
  Q["User query"] --> W["Browser Web Worker"]
  W --> V["Query vector"]
  E --> C["Cosine similarity per episode"]
  V --> C
  C --> R["Ranked and filtered collection"]
```

Corpus and query embeddings use the same pinned MiniLM revision, quantized `q8` model configuration, mean pooling, and normalization from [embedding-config.mjs](../web/src/embedding-config.mjs). The model is downloaded on first use; query inference happens in the browser worker. No OpenAI call is needed for a query.

The UI waits briefly after typing, ignores stale worker responses, checks that indexed text matches the current manifest, and falls back to BM25 if semantic search is unavailable. The source-outcome filter still filters dataset metadata; it is not a filter on predicted outcomes.

This implementation compares the query against the JSON vectors in memory. It has no approximate-nearest-neighbor service and has not been validated at thousands-of-video scale. Private uploaded sessions are not automatically searchable through this public collection index.

## 9. Telemetry features, failure detection, and anomalies

[core.py](../pipeline/robomind/core.py) derives a compact feature vector from recorded numeric data:

| Feature | Interpretation |
| --- | --- |
| Duration | Length of the demonstration |
| Path length | Sum of distances between successive recorded positions |
| Mean / maximum / standard deviation of speed | Typical movement, peak movement, and variation |
| Pause fraction | Fraction of speed samples below 0.01 m/s |
| Gripper transitions | Count of adjacent gripper changes exceeding the configured 0.1 threshold |
| Gripper range | Difference between largest and smallest gripper values |
| Mean action-position difference | Mean distance between commanded and observed positions, when both exist |

These are nine numeric features in total. Missing measurements remain missing until the training preprocessing handles them. A high speed, long pause, or action-position difference alone does not prove a task failure.

### Three failure-detection methods

| Method | Inputs | What is fitted locally? |
| --- | --- | --- |
| Telemetry | Numeric feature vector | Median imputation, scaling, logistic regression |
| Visual | OpenAI `failure_score` on assessable episodes | A classification threshold selected using validation data |
| Combined | Numeric features plus the visual failure score | Median imputation, scaling, logistic regression |

The project does not train or fine-tune GPT-5.4 mini or MiniLM. The locally trained failure models are small scikit-learn baselines, fitted when a valid dataset is passed to the evaluation command.

### Anomaly detection

Isolation Forest is fitted only on successful training episodes, after preprocessing. The pipeline negates its sample scores to produce an unusualness score for eligible episodes. This asks whether recorded behavior differs from the training examples of success; it does not establish whether the task failed or why. Anomaly fitting is part of the batch evaluation pipeline, not an additional trained detector run automatically on every new upload.

### Collection recommendations

The current recommendation logic in [cli.py](../pipeline/robomind/cli.py) groups episodes by task. It counts reviewed failures and successes, requests annotation when a group is unreviewed, and sorts groups by failure count and successful-example coverage. These are transparent rules, not a learned active-learning policy. No retraining experiment has yet shown that collecting the suggested data improves a robot policy.

## 10. How measurable evaluation is designed

Per-video scoring and benchmark evaluation answer different questions. A session score describes one recording. A benchmark compares predictions against independent ground truth across held-out recordings.

The batch evaluator in [evaluation.py](../pipeline/robomind/evaluation.py) applies these controls:

1. Use only human-reviewed binary success/failure labels; unknown labels are excluded.
2. Require at least 30 eligible episodes and five recording groups, with both outcomes in each split. The current 20-episode pilot cannot meet this floor.
3. Reject duplicate episode fingerprints. Imported DROID fingerprints derive from normalized telemetry; this is not a general visual near-duplicate detector.
4. Assign whole recording groups to train, validation, or test, targeting approximately 60/20/20 proportions by group splitting.
5. Freeze assignments and a dataset fingerprint in `splits.json`; changed data/annotations require a new experiment directory.
6. Fit preprocessing and trained models on training data only.
7. Select failure thresholds using validation F1, then evaluate on test data.
8. Report visual/combined coverage when some episodes lack assessable visual predictions.
9. Bootstrap recording groups 300 times for a 95% F1 interval when valid resamples are available.

Recording groups derive from organization/collector/date information in source UUIDs. They are a proxy for independence; repeated physical scenes across dates still need review. Foundation-model pretraining overlap is unknown.

| Metric | Question it answers |
| --- | --- |
| Precision | Of predicted failures, how many were reviewed failures? |
| Recall | Of reviewed failures, how many were detected? |
| F1 | How do precision and recall balance at the selected threshold? |
| `pr_auc` | How well are failures ranked across thresholds? The code computes scikit-learn **average precision**, stored under this field name |
| Confusion matrix | How many successes/failures were classified correctly or incorrectly? |
| Coverage | What fraction of held-out episodes could this method assess? |
| Group-bootstrap F1 interval | How variable is the estimate when recording groups are resampled? |

The search evaluator separately compares BM25 and semantic search using human relevance grades. It reports pooled nDCG@5 and Hit@5 on held-out queries and refuses unjudged top-five results. It does not claim exhaustive recall of every relevant item.

The annotation plan also calls for explanation and anomaly audits. A structurally valid AI response and passing software tests do not replace these quality measurements. See [ANNOTATION.md](ANNOTATION.md).

## 11. Storage and data contracts

| Location | What it stores | Public or private by design |
| --- | --- | --- |
| `data/cache/` | Downloaded source shards | Local processing data |
| `data/episodes/` | Per-episode JSON and Parquet | Local pipeline data |
| `data/media/` | Extracted public-dataset clips and thumbnails | Eligible for explicit public export |
| `web/public/data/` | Dashboard manifest, media, schema, and search embeddings | Public deployment assets |
| `data/sessions/sessions.sqlite` | Uploaded sessions and rating history | Private API storage |
| `data/sessions/<id>/` | Original video, normalized MP4, optional CSV | Private API storage |
| `data/analysis-cache/` | Validated assessments and inference ledger | Local/private working storage |
| `data/model-cache/` | Node-side embedding-model cache | Local working storage |
| `artifacts/experiment-*/` | Frozen split, evaluation report, and predictions | Generated research artifacts; not automatically published |

The `sessions` SQL table contains ID, creation time, task, criteria, status, error, duration, result JSON, telemetry-summary JSON, and content hash. The `ratings` table contains a target type/ID, score, notes, reviewer name, and time. Rating targets are either an uploaded session or a public episode; application checks validate those targets. This is not a SQL foreign-key relationship to the static public manifest.

Ratings append to history instead of overwriting the previous value. AI results live separately from that history. The JSON export contains the session and its ratings, making the stored assessment reviewable outside the dashboard.

The spending database has a separate `charges` table with reservation, actual cost, and state. Backups/migration must preserve it alongside session records and media. Moving only SQLite or only videos produces an incomplete backup.

`ROBOMIND_DATA_DIR` changes API storage. The batch CLI uses its own `--data` option. They share the cache/ledger only when configured to use the same data root.

## 12. API and access architecture

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Check readiness, key presence, limits, budget, and sign-in requirements |
| `POST /api/auth/login` | Exchange the shared reviewer password for an expiring API token |
| `POST /api/config/reload` | Reload local `.env` configuration for AI setup and resume waiting sessions |
| `GET /api/sessions` | List saved sessions and their current results/ratings |
| `POST /api/sessions` | Accept a multipart upload and queue evaluation |
| `GET /api/sessions/{id}` | Read one session |
| `GET` / `HEAD /api/sessions/{id}/video` | Stream normalized video, including byte-range responses |
| `POST /api/sessions/{id}/retry` | Retry an eligible failed/interrupted/waiting session |
| `GET /api/sessions/{id}/export` | Download the session as JSON |
| `GET` / `POST /api/ratings/{kind}/{id}` | Read or append human ratings for a `session` or `episode` |

Local development binds to localhost, with password access optional. Production configuration requires an access password, session secret, explicit HTTPS dashboard origins, and a data directory. On Railway, the configured data path must match an attached volume mount. Startup fails if these required settings are missing.

[access.py](../pipeline/robomind/access.py) issues HMAC-signed, expiring tokens. These are custom signed tokens, not an OAuth account system or standard JWT implementation. The browser keeps its API token in session storage and sends it in an Authorization header. Invalid/expired access returns 401.

Video players and download links use path-scoped signed URLs because they cannot use the shared fetch helper's Authorization header. These links expire within two hours. Anyone holding such a link can use it until expiry; signing out clears the browser token, while rotating the password/secret invalidates existing signatures. API tokens last 12 hours.

The service also checks mutation origins, configures CORS for the allowed frontend, rate-limits sign-in attempts, bounds uploads, and avoids caching private responses. CORS controls browser origins; backend token checks enforce access. All invited reviewers share the same library, and a reviewer-name field is not a verified per-user identity.

## 13. Cost control and reproducibility

The default inference allocation is $25 within the original $50 project budget. It is an application ledger limit, not a limit on the entire OpenAI account.

- Each request attempt reserves $0.10 in a SQLite transaction before making a paid call.
- Reported token usage replaces the reservation with an estimated actual cost when available.
- Requests with uncertain billing retain their reservation instead of being treated as free.
- Retries create separate reservations.
- The ledger survives restarts. Deleting it would discard the application's spending history.
- Cache identity includes the content fingerprint, task, media description/path, provider, model, prompt/version, schema, frame size, and request version.

Cache reuse requires the same complete fingerprint. Uploading the same bytes as a new UUID changes the media path, so cross-session deduplication is not guaranteed. A cache is also not a guarantee against every duplicate charge after a crash between provider completion and persistence.

Model/prompt provenance, pinned dataset revisions, dependency lockfiles, and frozen evaluation splits support reproducibility. External providers and data availability can still change. Token-cost constants in `vision.py` are configured estimates; consult provider pricing before a larger experiment rather than assuming those constants will stay current.

The first recorded live OpenAI session cost approximately $0.005649 and returned an achievement score that disagreed with its source success label. That proves the request/result/persistence path worked; the disagreement requires review and does not establish accuracy. Details are in [VALIDATION.md](VALIDATION.md).

## 14. Local and hosted deployment

### Local development

`scripts/dev.py` starts Vite on port 5173 and the API on port 8000. Vite proxies `/api`, so the browser can use relative URLs. The API reads the root `.env`, processes video locally, and saves files under `data/` by default. Ctrl+C stops the launcher-managed processes. Full commands are in the [README](../README.md).

### Hosted design

```mermaid
flowchart LR
  Browser["User browser"] --> Vercel["Vercel: React build and public DROID assets"]
  Browser -. "Private API calls and video uploads" .-> Railway["Railway: FastAPI container — deployment pending"]
  Railway --> Volume["Persistent volume at /data"]
  Railway --> OpenAI["OpenAI Responses API"]
```

Vercel serves static files. In the prepared hosted design, the browser sends uploads directly to Railway, where FFmpeg and the evaluation worker run. Videos do not pass through a Vercel function. The API's SQLite databases, videos, and inference ledger live on a volume that survives container replacement.

`VITE_API_BASE_URL` is the public Railway origin embedded into the frontend at build time. It is not an API key. `OPENAI_API_KEY`, the reviewer password, and the signing secret belong only in backend configuration. The API permits the exact dashboard origin through `ROBOMIND_ALLOWED_ORIGINS`.

The Docker image installs `requirements-api.lock`, copies Python source and the public manifest used to validate episode-rating IDs, and starts one API process. It does not package private uploads or secrets. `railway.toml` defines the Docker build, health endpoint, restart policy, and one replica; the volume still needs provisioning.

The optional Hugging Face Static Space bundle has the same static-hosting limitation: it needs a separate persistent API for new uploads and evaluations. See [DEPLOYMENT.md](DEPLOYMENT.md) for configuration and [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) for what has actually been deployed.

## 15. Repository map and commands

### Backend files

| File | Responsibility |
| --- | --- |
| [core.py](../pipeline/robomind/core.py) | Shared schemas, JSON persistence, fingerprints, telemetry validation/features, and measured observations |
| [ingest.py](../pipeline/robomind/ingest.py) | Pinned dataset downloads, episode extraction, normalization, clipping, provenance, and quarantine |
| [vision.py](../pipeline/robomind/vision.py) | Frame sampling, OpenAI requests, output/evidence validation, caching, and spending ledger |
| [evaluation.py](../pipeline/robomind/evaluation.py) | Grouped splits, baselines, thresholds, metrics, bootstrap intervals, and anomalies |
| [cli.py](../pipeline/robomind/cli.py) | Command entry point, annotation import/export, collection suggestions, and public export |
| [sessions.py](../pipeline/robomind/sessions.py) | API routes, upload storage, worker lifecycle, scoring rubric, playback, ratings, and exports |
| [access.py](../pipeline/robomind/access.py) | Reviewer sign-in, token validation, signed media URLs, and production checks |

### Frontend files

| File | Responsibility |
| --- | --- |
| [main.tsx](../web/src/main.tsx) | Overview, demonstration search/detail, collection review, benchmark display, charts, and navigation |
| [Sessions.tsx](../web/src/Sessions.tsx) | Upload form, status polling, results/evidence, retries, export links, and human-rating editor |
| [AccessGate.tsx](../web/src/AccessGate.tsx) | Reviewer sign-in interface and authenticated workspace gating |
| [api.ts](../web/src/api.ts) | API base URL, token storage, authenticated requests, and media URL construction |
| [search.mjs](../web/src/search.mjs) | Search-document construction, BM25, tokenization, and cosine similarity |
| [search.worker.ts](../web/src/search.worker.ts) | Browser query embedding |
| [embedding-config.mjs](../web/src/embedding-config.mjs) | Shared pinned model/revision, quantization, and pooling settings |
| [types.ts](../web/src/types.ts) | Public manifest/episode TypeScript contracts |
| [style.css](../web/src/style.css) | Application styling |

### Commands and scripts

| Command or script | What it does |
| --- | --- |
| `python scripts/dev.py` | Launches local frontend and API together using the active Python environment |
| `robomind-api` | Starts only the session API |
| `robomind ingest` | Downloads/prepares selected public episodes |
| `robomind validate` | Checks normalized episode telemetry |
| `robomind review --csv ...` | Exports an annotation worksheet |
| `robomind review --csv ... --apply` | Imports independently reviewed labels/tasks; a changed task invalidates stored episode analysis |
| `robomind analyze --budget ...` | Runs paid visual analysis for episodes with task intent; requires a key in the process environment |
| `robomind evaluate --out ...` | Runs the grouped benchmark when data requirements are met |
| `robomind export-demo` | Exports dashboard-ready public data and available experiment results |
| `npm run embed` in `web` | Uses [embed.mjs](../web/scripts/embed.mjs) to generate corpus embeddings |
| `npm run dev` in `web` | Starts only the Vite frontend |
| `npm run build` in `web` | Type-checks and produces the static build |
| `node scripts/evaluate-search.mjs ...` in `web` | Measures retrieval against held-out human judgments |
| [verify_media.py](../scripts/verify_media.py) | Decodes exported clips and checks frame-count alignment with telemetry |
| [package-space.sh](../scripts/package-space.sh) | Builds and packages a static Hugging Face Space directory |

The CLI's global `--data` option comes before its subcommand. Unlike the API, the CLI does not automatically read `.env`; the README shows how to load it before paid analysis. Dependency/runtime declarations are in `pyproject.toml`, `requirements.lock`, `requirements-api.lock`, `web/package.json`, and `web/package-lock.json`.

## 16. Testing and remaining work

| Check | What it establishes | What it does not establish |
| --- | --- | --- |
| Pipeline tests | Validation, split separation, frozen experiments, feature/label separation, and recommendation behavior | Real-world model accuracy |
| Session API tests | Upload handling, persistence, rating bounds/history, retries/resume, and ranged video responses | Production hosting availability |
| OpenAI-adapter tests | Request/schema construction, cache behavior, accounting, refusals, and evidence-reference checks | That every visual observation is true |
| Access tests | Protected routes, token scope/expiry, origin rules, rate limits, and fail-closed production settings | Per-user data isolation, which is not implemented |
| Frontend/search tests | UI interactions, request payloads, sign-in behavior, and ranking primitives | Complete browser/layout and retrieval-quality validation |
| Media verification | Exported clips decode and align with telemetry within one source frame | Whether a task succeeded |
| Production build | TypeScript/build compatibility for the checked environment | Runtime correctness of an undeployed backend |

Tests use fixtures and mocked provider calls where appropriate. Synthetic fixtures are not displayed as real robot performance results. The recorded live inference and live static-site checks provide additional, narrower evidence; see [VALIDATION.md](VALIDATION.md) and [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md).

Remaining work for the intended portfolio result:

1. Finish Railway sign-in/provisioning, persistent-data migration, backend secrets, and frontend API configuration.
2. Verify a full hosted upload/evaluation/review/export flow and persistence after a service restart.
3. Obtain reliable task intent for missing failure annotations and a larger, independently reviewed benchmark with adequate recording groups.
4. Collect search relevance judgments and audit explanation support and anomaly rankings.
5. Publish actual held-out results with coverage/uncertainty; do not substitute software test counts or a single AI score for model quality.
6. Add deletion/archiving and automated backups when expanding session storage. Per-user accounts and isolation would be needed for independent customers.

Potential later extensions include a durable job queue, object storage, a larger search index, richer multi-camera uploads, and a bounded agent that proposes experiments for review. These are future design options, not tools already integrated into this application.

## 17. How to describe the project in a portfolio

> RoboMind Explorer combines a real robotics dataset pipeline with a dashboard for searching demonstrations and evaluating uploaded robot videos. It uses FFmpeg and recorded telemetry to prepare evidence, an OpenAI vision model for structured assessments, browser-side MiniLM embeddings for semantic retrieval, and SQLite for saved sessions and human ratings. A separate grouped evaluation pipeline is designed to compare telemetry, visual, and combined failure detectors without mixing source labels with model outputs. The local evaluation workflow is implemented and the public collection dashboard is live; independent benchmark measurements and hosted upload processing remain in progress.

For operating instructions, use the [README](../README.md). For reviewing data and reporting defensible results, use the [annotation protocol](ANNOTATION.md). Dataset attribution and licensing are recorded in the README; this portfolio project is independent of the separately published RoboMIND robotics dataset.
