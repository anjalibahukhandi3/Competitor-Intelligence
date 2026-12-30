# Release checklist

The GitHub Pages site is a sample workspace. The API and worker require a separate host.

## Verified locally

- PostgreSQL 16 migrations from an empty database and the Python test suite with a memory-backed Celery broker.
- Next.js production build, lint, dependency audit and static export.
- PDF text extraction with a long multipage fixture and visual review of the [two-page example](docs/sample-report.pdf).
- Browser downloads of all six example PDFs, with text checks for each company and its report sections.
- Browser checks of report details, change impact, bulk monitoring requests and snapshot inspection with simulated API responses.

## Verify before public use

- Run a fresh crawl of a permitted site with known content. Check prices and source URLs against the resulting PDF. Confirm a second scan detects an actual change.
- Verify the configured Gemini model, Firecrawl, Tavily, email sender, worker and scheduler in the deployment environment. Check failed jobs, retries and delivery logs. Confirm the API and worker share the PDF volume.
- Replace JavaScript-readable bearer tokens with a reviewed session design. Add abuse controls, email verification and revocation on sign-out. Changing or resetting a password already signs out every device.
- Confirm the crawler enforces public destinations throughout redirects. Verify TLS, CORS, backups, restore procedures, monitoring and retention.
- Run the production containers and health checks on the target host. Test authorization with separate accounts.
- Resolve outstanding Python typing and formatting issues before adding those gates to CI.
