# Competitor Intelligence

Track changes to competitors’ homepages and pricing pages, review what changed, and turn the findings into downloadable reports.

[![Quality checks](https://github.com/anjalibahukhandi3/Competitor-Intelligence/actions/workflows/lint-test.yml/badge.svg?branch=main)](https://github.com/anjalibahukhandi3/Competitor-Intelligence/actions/workflows/lint-test.yml)

**[Open the live demo](https://anjalibahukhandi3.github.io/Competitor-Intelligence/)** · [Sample PDF](docs/sample-report.pdf) · [Screenshots](#screenshots) · [Run locally](#local-development)

## Try the demo

1. Open [Monitoring](https://anjalibahukhandi3.github.io/Competitor-Intelligence/monitoring/) and filter by **Pricing**. Orbitdesk lowered its price and Relaynest introduced a free plan.
2. Choose **Competitor Timeline** and inspect a sample snapshot.
3. Open [Reports](https://anjalibahukhandi3.github.io/Competitor-Intelligence/reports/) and select **View** or **PDF**. The six included reports use the same PDF renderer as the backend.

The demo runs in your browser with fictional companies. New scans and reports are simulated, and reloading resets edits. Only the six prebuilt examples have downloadable PDFs. The full application requires the backend and provider credentials.

## Screenshots

### Dashboard

[![Dashboard showing tracked companies, active monitoring, pricing changes and high-impact updates](docs/screenshots/dashboard.png)](https://anjalibahukhandi3.github.io/Competitor-Intelligence/dashboard/)

### Monitoring

![Monitoring feed with category and impact filters for competitor updates](docs/screenshots/monitoring.png)

### Reports

[![Six reports with summaries, status and PDF downloads](docs/screenshots/reports.png)](https://anjalibahukhandi3.github.io/Competitor-Intelligence/reports/)

<details>
<summary>View the homepage and competitor directory</summary>

![Competitor Intelligence homepage](docs/screenshots/home.png)

![Directory of sample competitors with website, industry and monitoring status](docs/screenshots/competitors.png)

</details>

## How it works

1. **Add competitors.** Register an account, then save the companies and websites you want to follow.
2. **Capture snapshots.** Run a scan manually or let the daily Celery job check each homepage and its `/pricing` page.
3. **Review changes.** Gemini helps classify updates by category and impact. Open a competitor’s timeline to inspect previous snapshots.
4. **Generate a report.** A background worker prepares the analysis. Open the completed report in the dashboard or download a PDF.

The Next.js dashboard calls a FastAPI backend. PostgreSQL stores competitor records and monitoring history. Celery and Redis handle background work. Firecrawl retrieves page content and Tavily provides research results.

The prototype uses one daily schedule for all competitors. Custom URL lists and individual scan schedules are still pending. See [production readiness](PRODUCTION_READINESS.md) for authentication limits and deployment risks.

## Report coverage

The worker saves structured research, pricing tiers, news, hiring, SWOT and recommendations before rendering the PDF. The PDF also includes recorded changes and the source URLs supplied by the research tools. The [example report](docs/sample-report.pdf) uses fictional data.

Firecrawl requests fresh Markdown for the homepage and pricing page. If pricing fails, the pricing agent checks the homepage and records that fallback. A failed scrape of both pages cannot create a new snapshot. A partial monitoring scan keeps the last known content for the unavailable page. The research and pricing prompts each use up to 120,000 characters per page.

When upgrading an existing installation, replace the retired Gemini model in your environment with a supported structured-output model. The examples use `GEMINI_MODEL=gemini-3.6-flash`. Restart the worker after updating settings. Generate a new report to refresh older PDFs. Missing historical evidence cannot be recovered from an old PDF.

## Repository structure

| Directory | Responsibility |
| --- | --- |
| [frontend/src](frontend/src) | Next.js pages, dashboard components and API requests |
| [src/api](src/api) and [src/domains](src/domains) | FastAPI routes, ownership checks, validation and database access |
| [src/ai](src/ai) | Website collection, search and structured analysis |
| [src/jobs](src/jobs) | Celery workers, daily scans and weekly reports |
| [src/core/pdf](src/core/pdf) | PDF layout and rendering |
| [migrations](migrations) and [docker](docker) | PostgreSQL schema and deployment templates |
| [tests](tests) and [docs/demo](docs/demo) | Automated checks and the static demonstration |

## Local development

Use Python 3.12 or 3.13, uv, Node.js with npm, and Docker Compose. Run the commands from the repository root in PowerShell.

1. Copy `.env.example` to `.env`, then set a unique `JWT_SECRET_KEY`. Supply `GEMINI_API_KEY`, `FIRECRAWL_API_KEY`, and `TAVILY_API_KEY` for scans and reports.
2. Start PostgreSQL and Redis with `docker compose -f docker/docker-compose.yml up -d db redis`. If `competitor_intel_db` or `competitor_intel_redis` already exists, inspect it with `docker ps -a`; reuse it if it is running or start it if stopped. Do not remove a container or volume that holds data.
3. Install dependencies and apply migrations:

   ```powershell
   uv sync
   uv run alembic upgrade head
   ```

4. Start the API in one terminal:

   ```powershell
   uv run uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. Start a Celery worker in another terminal. On Windows, use the solo pool:

   ```powershell
   uv run celery -A src.jobs.celery_app worker --loglevel=info --pool=solo
   ```

6. Start Celery Beat in a third terminal if you want scheduled jobs:

   ```powershell
   uv run celery -A src.jobs.celery_app beat --loglevel=info
   ```

7. Start the frontend in a fourth terminal:

   ```powershell
   Set-Location frontend
   if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
   npm.cmd ci
   npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
   ```

The frontend API base is configured in `frontend/.env.local` and should point to the API origin, normally `http://127.0.0.1:8000`. Development API documentation is at `/docs` on the API origin.

## Rebuild the GitHub Pages demo

From the repository root, install Python and Node dependencies and build the preview. No API keys or database are required.

```powershell
uv sync --frozen
npm.cmd ci --prefix frontend
node docs/demo/build.mjs
```

The script copies the frontend into a temporary directory, replaces authentication and API calls with [sample data](docs/demo/sample.js), renders example PDFs from the same fixtures and prints the static export directory. Publish the contents of that directory, including `.nojekyll`, to the root of the `gh-pages` branch. The export uses the `/Competitor-Intelligence` base path.

## Production deployment template

Production configuration is fail-closed: set `ENV=production`, `DEBUG=false`, use a unique random JWT secret, and provide explicit HTTPS CORS origins. Create `.env.production` from `.env.production.example`, replacing every placeholder. The PostgreSQL password must match `POSTGRES_PASSWORD` and the password in `DATABASE_URL`; the example uses URL-safe random hex to avoid URL-encoding ambiguity.

Build and start the production Compose stack:

```powershell
docker compose --env-file .env.production -f docker/docker-compose.production.yml config --quiet
docker compose --env-file .env.production -f docker/docker-compose.production.yml build
docker compose --env-file .env.production -f docker/docker-compose.production.yml run --rm web alembic upgrade head
docker compose --env-file .env.production -f docker/docker-compose.production.yml up -d
```

The production template keeps PostgreSQL and Redis private and binds the frontend and API to loopback. Put a TLS-terminating reverse proxy in front of them, route the frontend host to port 3000 and the API host to port 8000, and set `PUBLIC_API_BASE_URL` and `CORS_ALLOWED_ORIGINS` to those HTTPS origins. Report PDFs use a shared persistent volume between the API and worker. Back up PostgreSQL and that report volume before upgrades.

**This repository is not yet cleared for real users or sensitive production data.** The browser stores its bearer token in JavaScript-readable storage, and the application lacks login rate limiting, email verification, and password recovery. These are release blockers that require implementation and security review; stricter deployment settings alone do not solve them. A production deployment also needs a verified TLS proxy, provider credentials, backups, and monitoring configured for its host.

## Checks

Use a dedicated test database and Redis instance. Keep production credentials out of the test environment.

```powershell
uv run alembic upgrade head
uv run pytest tests/ -q
Set-Location frontend
npm.cmd ci
npm.cmd run lint
npm.cmd run build
```

The report integration tests create records and queue jobs. Point `DATABASE_URL` and `REDIS_URL` at isolated test services and run migrations before pytest. GitHub Actions starts PostgreSQL and Redis for these checks on main and develop pushes and pull requests. Set the repository variable `PUBLIC_API_BASE_URL` before tagging a release. Version tags such as `v1.0.0` publish backend, worker and frontend container images to GHCR. Publishing images does not deploy the API.

The repository currently has outstanding Black/isort formatting and mypy errors in legacy Python modules. Those checks are not CI gates until the existing codebase is brought into compliance; see [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) for the current release assessment.
