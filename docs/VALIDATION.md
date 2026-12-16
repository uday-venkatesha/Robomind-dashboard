# Implementation validation

Validated locally on 2026-12-15.

- 20 real DROID episodes imported: 10 source successes and 10 source failures.
- 40 camera clips fully decoded. Decoded frame counts match episode telemetry within one original frame.
- 20 episodes pass finite-value, timestamp ordering, and episode-boundary checks.
- Pinned MiniLM embedding generation completed for all 20 episodes.
- Nine Python tests, three search unit tests, and four UI interaction tests pass.
- TypeScript checking and Vite production build pass.
- npm dependency audit reports zero known vulnerabilities at validation time.
- The real-data evaluation command correctly refuses to publish benchmark metrics without sufficient human-reviewed labels.
- No paid inference requests were made. No API credentials are included in the public build.

Browser automation was unavailable (no connected browser). Component tests cover search, outcome filtering, evidence seeking, evaluation placeholders, and manifest-loading failures; they do not establish visual layout quality or browser-specific video playback behavior. A manual browser pass remains necessary.

The deterministic pilot is about 1 GB including raw cached shards and the embedding model; exported demo data is about 13 MB. The static bundle is about 40 MB including the lazily used browser inference runtime.

Research work still pending: verified task instructions for failure episodes, independent human outcome/relevance judgments, a larger curated set with adequate independent sessions, OpenAI visual inference, and held-out performance measurements. Publishing needs a Hugging Face login.

## Session upload extension

- Added local FastAPI + SQLite service and in-dashboard uploads, task criteria, 0–1 human ratings, independent AI task-achievement scores, history, JSON export, and optional telemetry CSV.
- An actual DROID clip was submitted through the development proxy and persisted as awaiting an AI key. No performance score was fabricated.
- Backend tests exercise real video decoding, invalid video handling, rating bounds, zero ratings, restart persistence, automatic resume after key setup (mocked provider), ranged video responses, and scoring abstention.
- Frontend tests exercise upload payloads, missing-key setup, offline handling, and saving a score of zero.
- Live OpenAI scoring remains unverified until a valid key is configured. Public persistent hosting and visual browser review remain outstanding.

Latest extension checks: 15 Python tests total (9 pipeline + 6 sessions), 8 UI tests, and 3 search tests pass. Production build passes. The live local API returned HTTP 200 for saved-video metadata and HTTP 206 for a byte-range playback request. Reload setup was tested with a mocked provider and with the real missing-key configuration.

OpenAI migration: the provider is now the OpenAI Responses API with GPT-5.4 mini. All 21 Python tests and 8 UI tests pass, and the production build passes. Additional provider tests cover image payloads, strict schemas, cached token costs, refusals, incomplete responses, invalid evidence, retry reservations, cache reuse, and rejection of legacy-provider-only credentials. No live paid request was made.

## First live OpenAI session

A live GPT-5.4 mini response completed and was persisted for the saved DROID upload. Estimated token cost: $0.005649 (4,796 input, 456 output tokens). Performance score: 0.25; five timestamped observations stored. This conflicts with the source success label and requires human review: one camera view and occlusion may limit the assessment. This validates API connectivity and persistence, not benchmark accuracy.

A live-data frame-extraction bug was fixed: rounded container duration placed the last seek after the terminal frame. Sampling now uses frame indices with conservative timestamps and an explicit JPEG-compatible pixel format. All 24 sampled frames from the real clip now decode, including the terminal frame.
