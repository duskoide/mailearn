# mailearn frontend

SvelteKit (Svelte 5, TypeScript) single-page app for mailearn, built with `@sveltejs/adapter-static`
in SPA mode (`fallback: 'index.html'`). Charts use [Observable Plot](https://observablehq.com/plot/).

The app talks to the FastAPI backend on the **same origin** (`/api/*`, `/auth/*`, `/collector.js`,
`/healthz`); the session is an HttpOnly cookie, so requests are plain relative `fetch` calls.

## Develop

```sh
# terminal 1, repo root: the backend on :8000
uv run uvicorn mailearn.app:app --reload --port 8000

# terminal 2
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies the backend paths to :8000
```

For the OAuth login to land back on the dev server, set `PUBLIC_URL`/`FRONTEND_URL` in the backend's
environment to match (e.g. `FRONTEND_URL=http://localhost:5173/`).

## Check and build

```sh
npm run check        # svelte-check (types + Svelte diagnostics)
npm run build        # static site in frontend/build
npm run preview      # serve the build on :4173 with the same backend proxy
```

In production Caddy serves `frontend/build` and falls back to `/index.html` for client-side routes
(see `deploy/Caddyfile`).

## Layout

- `src/routes/`: `/` dashboard (what to play next, note-type accuracy, timing), `/plays`,
  `/records`, `/bookmarklet`, `/account`. `+layout.svelte` loads `/api/me` and shows the landing
  or re-login page when it returns 401.
- `src/lib/api.ts`: fetch helper; any 401 switches the app to the logged-out / re-login state.
- `src/lib/components/`: views and charts. Colour tokens (light and dark) live in `src/app.css`.
