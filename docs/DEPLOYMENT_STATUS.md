# Deployment handoff — 2026-12-16 UTC

The **public dashboard is live** at https://robomind-explorer.vercel.app. The Railway evaluation backend is not deployed yet, so cloud uploads, scoring, and saved-session access are not available. Earlier provider connection failures were intermittent; the retry confirmed a successful Vercel deployment of the latest GitHub commit.

- Vercel authenticated account: `uday-venkatesha`.
- Linked project: `uday-venkateshas-projects/robomind-explorer`.
- Project ID: `prj_lWeM26QrAtvQ04m212EmS5DStPKC`.
- Frontend root: `web`; Vite, Node 24, `npm ci`, `npm run build`, output `dist`.
- Production deployment: `dpl_7vc3QW3LhSTAMsuvQGrd26QtFEYg`, status `READY`, commit `c435e3ab729fe68a62ddadc3b920267216d6c763`. Vercel is connected to `uday-venkatesha/Robomind-dashboard`, with Git root `web`.
- The public homepage and 20-episode manifest returned HTTP 200; a sample video supported byte-range playback (HTTP 206). No frontend API base URL is configured yet.
- The redundant local upload was stopped after discovering the successful GitHub deployment.
- Railway CLI 5.89.4 is downloaded at `/private/tmp/robomind-railway-cli/railway`.
- Railway device authentication again failed with reset/timeout errors. Direct browser sign-in was opened and still needs the user to complete it. No successful Railway login has been confirmed. Expired login links/codes must be replaced with a fresh `railway login` flow.
- Local API and dashboard background processes were stopped at the user's request; ports 8000 and 5173 were verified closed.
- No Railway project, paid service, volume, or cloud secret has been created by this deployment attempt.

Prepared locally:

- Password protection, expiring media/export links, CORS, queue limit, production configuration checks, and Docker/Railway configuration.
- Generated credentials in ignored `.env.deployment` with owner-only permissions. Do not display or commit this file.
- Existing OpenAI key remains in ignored `.env`.
- Private migration archive: `artifacts/robomind-data.tar.gz`, containing one saved session and the cache/spending ledger ($0.005649 already spent). Migration is not yet performed.
- Production build and application tests pass. Build artifact inspection found no configured secret or private session database.

To finish, authenticate Railway, create one API service and a volume at `/data`, configure backend secrets through stdin or the provider's encrypted environment settings, restore the migration archive, and deploy. Then set Vercel's public `VITE_API_BASE_URL` to the Railway origin, redeploy the dashboard, and set `ROBOMIND_ALLOWED_ORIGINS=https://robomind-explorer.vercel.app`. See [DEPLOYMENT.md](DEPLOYMENT.md) for configuration and verification. Finish by testing a real upload and checking persistence after a backend restart; neither cloud check has run yet.
