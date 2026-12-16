# Deployment handoff — 2026-12-16 UTC

The application is prepared for Vercel + Railway but is **not live**. Network connections to both providers failed repeatedly, including outside the sandbox.

- Vercel authenticated account: `uday-venkatesha`.
- Linked project: `uday-venkateshas-projects/robomind-explorer`.
- Project ID: `prj_lWeM26QrAtvQ04m212EmS5DStPKC`.
- Frontend root: `web`; Vite, Node 24, `npm ci`, `npm run build`, output `dist`.
- Production deployment attempts returned `fetch failed`; direct API requests timed out.
- Railway CLI 5.89.4 is downloaded at `/private/tmp/robomind-railway-cli/railway`.
- Railway device authentication did not finish: its OAuth connection was reset. The earlier device code should not be reused; start a fresh login after connectivity returns.
- No Railway project, paid service, volume, or cloud secret has been created by this deployment attempt.

Prepared locally:

- Password protection, expiring media/export links, CORS, queue limit, production configuration checks, and Docker/Railway configuration.
- Generated credentials in ignored `.env.deployment` with owner-only permissions. Do not display or commit this file.
- Existing OpenAI key remains in ignored `.env`.
- Private migration archive: `artifacts/robomind-data.tar.gz`, containing one saved session and the cache/spending ledger ($0.005649 already spent). Migration is not yet performed.
- Production build and application tests pass. Build artifact inspection found no configured secret or private session database.

To resume, authenticate Railway, create one API service and a volume at `/data`, configure backend secrets through stdin or the provider's encrypted environment settings, restore the migration archive, and deploy. Then set Vercel's public `VITE_API_BASE_URL` to the Railway origin, deploy the dashboard, and allow its exact production origin in `ROBOMIND_ALLOWED_ORIGINS`. See [DEPLOYMENT.md](DEPLOYMENT.md) for configuration and verification. Finish by testing a real upload and checking persistence after a backend restart; neither cloud check has run yet.
