# Competitor Intelligence dashboard

The Next.js app uses the FastAPI origin configured in `.env.local`. Follow the [repository setup](../README.md#local-development) to start PostgreSQL, Redis, the API and worker.

Run `npm ci`, then `npm run dev` from this directory. Run `npm run lint` and `npm run build` before publishing. Set `NEXT_PUBLIC_API_BASE_URL` before building the production image.

The [GitHub Pages preview](../README.md#rebuild-the-github-pages-demo) uses a separate static export with fictional data. No production credentials belong in the preview.
