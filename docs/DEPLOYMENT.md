# Vercel dashboard and Railway evaluation API

The Vite dashboard is static. Video uploads go directly from the browser to the Railway API, so Vercel's function request-size limit does not apply. The API uses one process and one evaluation worker. Do not add replicas: its SQLite store, job queue, rate limit, and local volume assume one instance.

## Railway

Deploy the repository's `Dockerfile` using `railway.toml`. Attach a persistent volume at `/data` before the first upload. Configure:

| Variable | Value |
| --- | --- |
| `ROBOMIND_ENV` | `production` |
| `ROBOMIND_DATA_DIR` | `/data` |
| `ROBOMIND_ALLOWED_ORIGINS` | Exact HTTPS Vercel production origin; comma-separated if adding a custom domain |
| `ROBOMIND_ACCESS_PASSWORD` | Random password of at least 16 characters |
| `ROBOMIND_SESSION_SECRET` | Random secret of at least 32 characters |
| `OPENAI_API_KEY` | Existing OpenAI project key; backend only |
| `ROBOMIND_INFERENCE_CAP_USD` | `25` when migrating the existing budget ledger |

Keep the service on one replica. Railway supplies `PORT`; the image binds `0.0.0.0`. The health check is `/api/health`. Configure a hosting spending limit in Railway separately: the application ledger only limits requests sent through this application, not hosting charges or other uses of the OpenAI key.

Persistent files:

- `/data/sessions/sessions.sqlite`: sessions and human rating history.
- `/data/sessions/<id>/`: original upload, normalized video, optional telemetry.
- `/data/analysis-cache/`: cached assessments and `budget.sqlite` spending ledger.

Back up both SQLite databases and the session directories together. Use SQLite's backup API while the service is running, or stop writes before copying databases. When moving from local development, migrate both `data/sessions` and `data/analysis-cache`; never reset the budget ledger during a redeploy. If no ledger is migrated, deduct already-spent costs from the cloud cap. Do not put private data or secrets into a Docker image, source repository, or Vercel public directory.

## Vercel

Set the project root to `web`, framework to Vite, and `VITE_API_BASE_URL` to the HTTPS Railway service origin with no `/api` suffix. `web/vercel.json` specifies install/build/output settings. Redeploy after changing this variable because Vite embeds it at build time. It is a public URL, not a secret.

## Reviewer access

The public DROID collection remains browsable. Uploads, saved sessions, video playback, exports, and ratings require reviewer sign-in. Reviewers share one library; this is not a multi-tenant account system. A sign-in lasts 12 hours and is held in browser session storage. Video and download URLs have a path-specific signature and expire within two hours; anyone given one can use it until expiry. Signing out clears this browser's API token; rotating the access password or session secret invalidates all existing tokens and signed links.

The local `.env.deployment` file contains generated access credentials and has owner-only filesystem permissions. It is ignored by Git, Railway uploads, and Docker. Share the reviewer password privately; never share the session secret or OpenAI key.

## Verification and recovery

Verify the public dashboard and sample clips, then sign in, upload a short demonstration with clear criteria, wait for a real result, save a human rating, export JSON, and confirm those records remain after a service restart. Unauthenticated API reads and uploads must return 401. An interrupted evaluation is marked interrupted and can be retried; uncertain billed requests retain their budget reservation. Queue depth is limited to five uploads. Video limit is 100 MB / 120 seconds; session storage stops accepting uploads around 1 GB and also reserves disk headroom.

Preview Vercel domains are not automatically trusted. Add a specific preview origin only if it should access the private API. For a public portfolio, share the production URL.
