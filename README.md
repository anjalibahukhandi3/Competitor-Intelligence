# Competitor Intelligence

Track changes to competitors’ websites, see how their prices move, compare them with your own company, and turn the findings into downloadable reports.

[![Quality checks](https://github.com/anjalibahukhandi3/Competitor-Intelligence/actions/workflows/lint-test.yml/badge.svg?branch=main)](https://github.com/anjalibahukhandi3/Competitor-Intelligence/actions/workflows/lint-test.yml)

**[Open the live demo](https://anjalibahukhandi3.github.io/Competitor-Intelligence/)** · [Sample PDF](docs/sample-report.pdf) · [Screenshots](#screenshots) · [Run locally](#local-development)

## Try the demo

1. Open [Monitoring](https://anjalibahukhandi3.github.io/Competitor-Intelligence/monitoring/) and filter by **Pricing**. Orbitdesk lowered its price and Relaynest introduced a free plan.
2. Open the **Timeline** tab and inspect a sample snapshot.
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
2. **Capture snapshots.** Run a scan manually or let the scheduler do it. New competitors are checked once a day, on their homepage and `/pricing` page.
3. **Review changes.** Gemini helps classify updates by category and impact. Open a competitor’s timeline to inspect previous snapshots.
4. **Generate a report.** A background worker prepares the analysis. Open the completed report in the dashboard or download a PDF.

The Next.js dashboard calls a FastAPI backend. PostgreSQL stores competitor records and monitoring history. Celery and Redis handle background work. Firecrawl retrieves page content and Tavily provides research results.

See [production readiness](PRODUCTION_READINESS.md) for authentication limits and deployment risks.

## Features

- **Compare** shows companies side by side: prices, plans, features and hiring. Add your own company, or mark one as yours in the Competitors menu, and it comes first.
- **True cost** reads the fees on a company's own fees, terms and pricing pages. A fee is shown only when its exact words and every figure are on the page.
- **Promise check** compares the claims on a company's homepage with up to 200 recent App Store reviews. The AI matches reviews to claims, and the app counts them. It needs the app's App Store address.
- **Price history** charts what each plan cost and lists every price change. Prices are read when a watched pricing page changes and when a report is made.
- **Ask your data** answers questions such as “Who raised prices this month?” with Gemini, from saved records only, and lists the records it used.
- **Choose what to watch** sets up to eight pages per competitor and how often they are checked, from every 6 hours to once a week. Celery Beat looks for due checks every hour. Each page is one Firecrawl request per check.
- **Before and after** compares pictures of a page from two checks and marks the areas that changed. Pictures are kept in `storage/screenshots`.
- **Alerts** go out by email, Slack or WhatsApp after a check finds a change. All three are off until you set them up.

### Set up alerts

Open **Alerts** in the app to switch a channel on and send a test.

| Channel | What it needs |
|---|---|
| Email | `RESEND_API_KEY` and `SENDER_EMAIL` in `.env`, with the sender's domain verified in Resend |
| Slack | An [incoming webhook](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) address, pasted on the Alerts page |
| WhatsApp | `WHATSAPP_ACCESS_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID` in `.env`, from a WhatsApp Business account, and an approved message template named `competitor_alert` with two variables in its body |

Restart the API and the worker after changing `.env`.

### Try it with sample data

Register a new account, then fill it with four fictional companies and half a year of prices, changes and pictures. The script replaces that account's competitors, and asks first:

```powershell
uv run python create_test_data.py you@example.com
```

## Where each feature lives

Every screen in `frontend/src/app` calls the API through `frontend/src/services/api.js`. The API routes are in `src/api/v1`, the rules and database tables in `src/domains`, and the background jobs in `src/jobs`, one file for each kind. Table changes are in `migrations/versions`.

| Feature | Screen | API route file | Rules and tables | Background job |
|---|---|---|---|---|
| Sign-up, sign-in, profile and passwords | `auth/`, `settings` | `auth.py` | `users` | None |
| Competitors, and what to watch | `competitors` | `competitors.py` | `competitors` | `trigger_monitoring_polling` |
| Monitoring, before and after | `monitoring` | `monitoring.py`, `snapshots.py` | `snapshots` | `run_competitor_monitoring_task` |
| Reports and PDFs | `reports` | `reports.py` | `reports`, `src/ai`, `src/core/pdf` | `generate_report_task`, `trigger_weekly_report_emails` |
| Compare | `compare` | `comparison.py` | `comparison` | Uses saved prices and reports |
| Price history | `prices` | `prices.py` | `prices` | Read during checks and reports |
| True cost | `true-cost` | `fees.py` | `fees`, `evidence` | `read_fees_task` |
| Promise check | `promises` | `promises.py` | `promises`, `evidence` | `check_promises_task` |
| Ask your data | `ask` | `ask.py` | `ask` | None |
| Alerts | `alerts` | `alerts.py` | `alerts` | `send_change_alerts_task` |

`docs/demo` holds sample data for the public demo only. The app itself never uses it.

## Report coverage

The worker saves structured research, pricing tiers, news, hiring, SWOT and recommendations before rendering the PDF. The PDF also includes recorded changes and the source URLs supplied by the research tools. The [example report](docs/sample-report.pdf) uses fictional data.

Reports use the full layout when [Pango](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html) is installed, as it is in the Docker images. Without it, which is common on Windows, the same content is written in a simpler layout. To rebuild the PDFs of finished reports, run `uv run python regenerate_pdfs.py --all`.

Firecrawl requests fresh Markdown for the homepage and pricing page. If pricing fails or shows the homepage, the pricing agent uses the homepage and records that fallback. A failed scrape of both pages cannot create a new snapshot. A partial monitoring scan keeps the last known content for the unavailable page, while a page that no longer exists (404 or 410) counts as removed. The research and pricing prompts each use up to 120,000 characters per page, without link addresses.

When upgrading an existing installation, replace the retired Gemini model in your environment with a supported structured-output model. The examples use `GEMINI_MODEL=gemini-3.6-flash`. Free keys allow about 5 requests a minute and one report makes 5, so calls are paced by `GEMINI_REQUESTS_PER_MINUTE`. Google also allows a free key only a few requests a day, 20 for each model in December 2026, which is about three reports, because busy periods cost extra requests. A report that fails at its last step keeps what it collected for a day, so trying again takes one request. Raise the pace for a paid key. Restart the worker after updating settings. Generate a new report to refresh older PDFs. Missing historical evidence cannot be recovered from an old PDF.

## Repository structure

| Directory | Responsibility |
| --- | --- |
| [frontend/src](frontend/src) | Next.js pages, dashboard components and API requests |
| [src/api](src/api) and [src/domains](src/domains) | FastAPI routes, ownership checks, validation and database access |
| [src/ai](src/ai) | Website collection, search and structured analysis |
| [src/jobs](src/jobs) | Celery workers, scheduled checks, alerts and weekly reports |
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

The production template keeps PostgreSQL and Redis private and binds the frontend and API to loopback. Put a TLS-terminating reverse proxy in front of them, route the frontend host to port 3000 and the API host to port 8000, and set `PUBLIC_API_BASE_URL` and `CORS_ALLOWED_ORIGINS` to those HTTPS origins. Both hosts must belong to the same domain, such as `app.example.com` and `api.example.com`, or browsers will not send the sign-in cookie. The proxy must send `X-Forwarded-For`, because sign-in limits count per visitor. If it reaches the API from outside Docker's usual networks, add its address to `FORWARDED_ALLOW_IPS` in the compose file. Report PDFs use a shared persistent volume between the API and worker. Back up PostgreSQL and that report volume before upgrades.

**This repository is not yet cleared for real users or sensitive production data.** Sign-in uses the design below, which still needs an independent security review. A production deployment also needs a verified TLS proxy, provider credentials, backups, and monitoring configured for its host.

### How sign-in is protected

- The browser holds the sign-in in a cookie that scripts on the page cannot read. The API accepts changes made with it only from the addresses in `CORS_ALLOWED_ORIGINS`. Scripts can send the token from `POST /auth/login` in an `Authorization: Bearer` header instead.
- Every sign-in is recorded in `user_sessions`. Signing out ends that one, and a new password ends all of them.
- After 10 wrong passwords in 15 minutes, a visitor has to wait, or reset the password, before trying that account again. Sign-ups are limited to 20 an hour for each network address, and so are requests for account emails. The counts are kept in Redis; without Redis nothing is blocked.
- In production, new users open an emailed link and enter their password there before their first sign-in. `REQUIRE_EMAIL_VERIFICATION` changes this. Accounts from before this version count as confirmed.

## Checks

PostgreSQL and Redis must be running. The tests never use the app's own data: they create a second database on the same server, named after the one in `DATABASE_URL` with `_test` added, and use Redis database 15. Set `TEST_DATABASE_URL` or `TEST_REDIS_URL` to choose others. Keep production credentials out of the test environment.

```powershell
uv run pytest tests/ -q
Set-Location frontend
npm.cmd ci
npm.cmd run lint
npm.cmd run build
```

GitHub Actions starts PostgreSQL and Redis for these checks on main and develop pushes and pull requests. Set the repository variable `PUBLIC_API_BASE_URL` before tagging a release. Version tags such as `v1.0.0` publish backend, worker and frontend container images to GHCR. Publishing images does not deploy the API.

The repository currently has outstanding Black/isort formatting and mypy errors in legacy Python modules. Those checks are not CI gates until the existing codebase is brought into compliance; see [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) for the current release assessment.
