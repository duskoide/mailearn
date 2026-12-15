# mailearn

maimai DX progression analysis for a small group of players. It shows *where* accuracy is lost (by note type, difficulty and chart constant) and what to practise next.

**Unofficial fan project. Not affiliated with SEGA.** Player records and chart constants come from [maishift](https://maimai.shiftpsh.com).

## How it works

- **Login:** players log in with maishift OAuth. The backend stores their maishift tokens encrypted.
- **Best scores:** taken from maishift (`/me/records`). They are re-fetched only when maishift has a newer sync.
- **Per-play judgments:** each player creates a personal bookmarklet on the site and runs it on maimai DX NET. It loads `/collector.js`, asks the server for the newest play it already has, then reads each newer play's detail page and uploads it: the note-type × judgment table, fast/late, combo and sync. DX NET keeps only the latest 50 plays, so run it after every session.
- **Checks on upload:** the server recomputes each play's DX score, note count and break-loss range, and flags any play that fails.
- **Disconnecting:** `DELETE /api/me` revokes the maishift grant and deletes all of that player's data.

## Develop

```sh
uv sync
cp .env.example .env                          # fill CLIENT_ID, MAISHIFT_API_KEY
uv run python -m mailearn.cli gen-key         # paste into TOKEN_ENC_KEY
uv run python -m mailearn.cli sync-charts     # chart constants (the server also syncs daily)
uv run uvicorn mailearn.app:app --reload      # API docs at http://localhost:8000/api/docs
uv run pytest
```

For local login, register `http://localhost:8000/auth/callback` as a redirect URL on maishift.

## Deploy (Proxmox, IPv6-only, Cloudflare Tunnel)

`compose.yaml` chains `cloudflared` → `caddy` (plain HTTP; routes `/api`, `/auth` and `/collector.js` to FastAPI, and serves the SvelteKit static build from `frontend/build`) → `api` (SQLite in `./data`).

1. **Docker:** enable IPv6 on the host. The compose network sets `enable_ipv6`, and `cloudflared` uses `--edge-ip-version 6`.
2. **Cloudflare:** in Zero Trust, create a tunnel with public hostname `https://<domain>` → `http://caddy:80`, and put its token in `CLOUDFLARE_TUNNEL_TOKEN`.
3. **Environment:** set `PUBLIC_URL=https://<domain>`.
4. **maishift:** register `https://<domain>/auth/callback` as a redirect URL.
5. **Start:** run `docker compose up -d --build`.
