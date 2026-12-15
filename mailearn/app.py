"""FastAPI backend. Run: uv run uvicorn mailearn.app:app --reload"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from . import analytics, community, db, housekeeping, recommend
from .config import DXNET_ORIGINS, Settings
from .ingest import latest_key, parse_upload, store_plays
from .maishift_client import Maishift, MaishiftError, ReloginRequired, pkce_pair

STATIC = Path(__file__).parent / "static"
SESSION_COOKIE = "ml_session"
STATE_COOKIE = "ml_oauth_state"
NOTICE = ("mailearn is an unofficial fan project. Not affiliated with SEGA. "
          "Player data and chart constants via maishift (maimai.shiftpsh.com).")


class RateLimiter:
    """In-memory sliding window (single worker process)."""

    def __init__(self):
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float) -> bool:
        now = time.time()
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < window]
            if len(hits) >= limit:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            if len(self._hits) > 10000:  # drop idle keys
                self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < window}
            return True


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_app(settings: Settings | None = None, maishift: Maishift | None = None) -> FastAPI:
    s = settings or Settings.from_env()
    ms = maishift or Maishift(s)
    db.init(s.db_path)
    stop = threading.Event()

    def background_job():
        while not stop.is_set():
            con = db.connect(s.db_path)
            try:
                for region in s.chart_regions:
                    row = con.execute("SELECT v FROM meta WHERE k=?", (f"charts_synced:{region}",)).fetchone()
                    if not row or time.time() - float(row[0]) > 86400:
                        ms.sync_charts(con, region)
            except Exception as e:  # keep the loop alive; retry next round
                print(f"chart sync failed: {e}")
            try:
                checked = housekeeping.check_connections(con, ms)
                purged = housekeeping.purge_disconnected(con)
                if checked["lost"] or checked["errors"] or purged:
                    print(f"housekeeping: {checked}, purged {purged} disconnected player(s)")
            except Exception as e:
                print(f"housekeeping failed: {e}")
            try:
                for region, band in community.bands_needed(con):
                    n = community.sync_band(con, ms, region, band, sleep=stop.wait)
                    print(f"community stats: {region} {band[0]}-{band[1]}, {n} charts")
            except Exception as e:  # recommendations fall back to the own-curve rules
                print(f"community stats failed: {e}")
            finally:
                con.close()
            stop.wait(3600)

    @asynccontextmanager
    async def lifespan(_app):
        if s.background_jobs:
            threading.Thread(target=background_job, daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="mailearn", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings, app.state.maishift = s, ms
    # Only DX NET pages may call the API cross-origin (the bookmarklet), without cookies.
    app.add_middleware(
        CORSMiddleware, allow_origins=list(DXNET_ORIGINS), allow_credentials=False,
        allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"], max_age=600,
    )

    def get_db():
        con = db.connect(s.db_path)
        try:
            yield con
        finally:
            con.close()

    def current_player(request: Request, con: sqlite3.Connection = Depends(get_db)) -> str:
        sid = request.cookies.get(SESSION_COOKIE)
        if sid:
            row = con.execute("SELECT player_id FROM sessions WHERE id_hash=? AND expires_at>?",
                              (_hash(sid), time.time())).fetchone()
            if row:
                return row[0]
        raise HTTPException(401, "not logged in")

    limiter = RateLimiter()

    def upload_player(request: Request, con: sqlite3.Connection = Depends(get_db)) -> str:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            h = _hash(auth[7:])
            # Per token, per endpoint: a normal run is 1 cursor call + 1 upload.
            if not limiter.allow(f"{request.url.path}:{h}", limit=30, window=3600):
                raise HTTPException(429, "too many uploads; try again later", headers={"Retry-After": "600"})
            row = con.execute("SELECT player_id FROM players WHERE upload_token_hash=?", (h,)).fetchone()
            if row:
                return row[0]
        raise HTTPException(401, "invalid upload token")

    @app.exception_handler(MaishiftError)
    async def _maishift_err(_req, e: MaishiftError):
        if e.status == 429:
            return JSONResponse({"error": "maishift rate limit, try again shortly"}, status_code=503,
                                headers={"Retry-After": str(int(e.retry_after or 30))})
        return JSONResponse({"error": f"maishift error: {e.detail}"}, status_code=502)

    @app.exception_handler(ReloginRequired)
    async def _relogin(_req, _e):
        return JSONResponse({"error": "maishift authorization expired; log in again", "relogin": True}, 401)

    # ---- auth ------------------------------------------------------------
    @app.get("/auth/login")
    def login(con: sqlite3.Connection = Depends(get_db)):
        verifier, challenge = pkce_pair()
        state = secrets.token_urlsafe(24)
        con.execute("DELETE FROM oauth_pending WHERE created_at < ?", (time.time() - 600,))
        con.execute("INSERT INTO oauth_pending VALUES (?,?,?)", (state, verifier, time.time()))
        resp = RedirectResponse(ms.authorize_url(state, challenge), status_code=302)
        # Lax, not Strict: the cookie must survive the top-level redirect back from maishift.
        resp.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, secure=s.secure_cookies,
                        samesite="lax", path="/auth")
        return resp

    @app.get("/auth/callback")
    def callback(request: Request, code: str | None = None, state: str | None = None,
                 error: str | None = None, con: sqlite3.Connection = Depends(get_db)):
        if error or not code or not state or request.cookies.get(STATE_COOKIE) != state:
            raise HTTPException(400, f"authorization failed: {error or 'state mismatch'}")
        row = con.execute("DELETE FROM oauth_pending WHERE state=? AND created_at>? RETURNING verifier",
                          (state, time.time() - 600)).fetchone()
        if not row:
            raise HTTPException(400, "authorization expired; try again")
        tok = ms.exchange_code(code, row[0])
        me = ms.me(tok["access_token"])
        pid = str(me["playerId"])
        con.execute(
            "INSERT INTO players (player_id, handle, region, profile_json) VALUES (?,?,?,?)"
            " ON CONFLICT(player_id) DO UPDATE SET handle=excluded.handle, region=excluded.region,"
            " profile_json=excluded.profile_json, updated_at=CURRENT_TIMESTAMP",
            (pid, me.get("handle"), me.get("region"), json.dumps(me, ensure_ascii=False)),
        )
        ms.save_tokens(con, pid, tok)
        sid = secrets.token_urlsafe(32)
        con.execute("INSERT INTO sessions VALUES (?,?,?)", (_hash(sid), pid, time.time() + s.session_days * 86400))
        resp = RedirectResponse(s.frontend_url, status_code=302)
        resp.set_cookie(SESSION_COOKIE, sid, max_age=s.session_days * 86400, httponly=True,
                        secure=s.secure_cookies, samesite="lax", path="/")
        resp.delete_cookie(STATE_COOKIE, path="/auth")
        return resp

    @app.post("/auth/logout")
    def logout(request: Request, response: Response, con: sqlite3.Connection = Depends(get_db)):
        sid = request.cookies.get(SESSION_COOKIE)
        if sid:
            con.execute("DELETE FROM sessions WHERE id_hash=?", (_hash(sid),))
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    # ---- account ---------------------------------------------------------
    @app.get("/api/meta")
    def meta():
        return {"notice": NOTICE}

    @app.get("/api/me")
    def me(pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        p = con.execute("SELECT handle, region, needs_relogin, relogin_since, upload_token_hash IS NOT NULL AS has_upload,"
                        " records_synced_at, profile_json FROM players WHERE player_id=?", (pid,)).fetchone()
        profile = (json.loads(p["profile_json"]) if p["profile_json"] else {}).get("profile") or {}
        n_plays = con.execute("SELECT COUNT(*) FROM plays WHERE player_id=?", (pid,)).fetchone()[0]
        n_rec = con.execute("SELECT COUNT(*) FROM records WHERE player_id=?", (pid,)).fetchone()[0]
        return {"playerId": pid, "handle": p["handle"], "region": p["region"],
                # in-game name and icon; the icon is SEGA's URL as maishift gives it (hotlinked, not copied)
                "name": profile.get("name"), "iconUrl": profile.get("iconUrl"),
                "needsRelogin": bool(p["needs_relogin"]), "hasUploadToken": bool(p["has_upload"]),
                "recordsSyncedAt": p["records_synced_at"], "plays": n_plays, "records": n_rec,
                # when lost maishift access, data is deleted at this time unless the player logs in again
                "deleteAt": (datetime.fromtimestamp(p["relogin_since"] + housekeeping.RELOGIN_GRACE_DAYS * 86400,
                                                    timezone.utc).isoformat()
                             if p["needs_relogin"] and p["relogin_since"] else None)}

    @app.delete("/api/me")
    def delete_me(response: Response, pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        """Disconnect: revoke the maishift grant and delete everything we hold for this player."""
        row = con.execute("SELECT refresh_token_enc, access_token_enc FROM players WHERE player_id=?",
                          (pid,)).fetchone()
        for enc in row:
            if tok := ms.dec(enc):
                ms.revoke(tok)
        con.execute("DELETE FROM players WHERE player_id=?", (pid,))  # cascades to all player data
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"deleted": True}

    @app.post("/api/me/upload-token")
    def new_upload_token(pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        """Create (or rotate) the bookmarklet token. Shown once; only its hash is stored."""
        token = "mlu_" + secrets.token_urlsafe(32)
        con.execute("UPDATE players SET upload_token_hash=? WHERE player_id=?", (_hash(token), pid))
        base = s.public_url.rstrip("/")
        loader = (
            "javascript:(()=>{window.__MAILEARN={endpoint:" + json.dumps(base) + ",token:" + json.dumps(token)
            + "};const s=document.createElement('script');s.src=" + json.dumps(base + "/collector.js?t=")
            + "+Date.now();document.body.appendChild(s)})()"
        )
        return {"token": token, "bookmarklet": loader}

    @app.post("/api/me/records/refresh")
    def refresh_records(force: bool = False, pid: str = Depends(current_player),
                        con: sqlite3.Connection = Depends(get_db)):
        return ms.refresh_records(con, pid, force=force)

    # ---- bookmarklet upload (cross-origin from DX NET, token auth) --------
    @app.get("/api/plays/cursor")
    def cursor(pid: str = Depends(upload_player), con: sqlite3.Connection = Depends(get_db)):
        return {"lastKey": latest_key(con, pid)}

    @app.post("/api/plays")
    async def upload(request: Request, con: sqlite3.Connection = Depends(get_db),
                     pid: str = Depends(upload_player)):
        body = await request.body()
        if len(body) > 2_000_000:
            raise HTTPException(413, "upload too large")
        try:
            raw = json.loads(body)
            if not isinstance(raw, dict) or len(raw.get("plays") or []) > 100:
                raise HTTPException(422, "invalid upload: expected an object with at most 100 plays")
            up = parse_upload(raw)
        except json.JSONDecodeError:
            raise HTTPException(422, "invalid upload: not JSON")
        except ValidationError as e:
            raise HTTPException(422, f"invalid upload: {e.error_count()} error(s), first: {e.errors()[0]['msg']}")
        return store_plays(con, pid, up)

    @app.get("/collector.js")
    def collector():
        return FileResponse(STATIC / "collector.js", media_type="text/javascript",
                            headers={"Cache-Control": "no-cache"})

    # ---- analytics -------------------------------------------------------
    @app.get("/api/me/stats/note-types")
    def stats_note_types(group: Literal["difficulty", "level", "constant"] = "difficulty",
                         pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        return analytics.note_type_stats(con, pid, group)

    @app.get("/api/me/stats/timing")
    def stats_timing(pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        return analytics.timing(con, pid)

    @app.get("/api/me/plays")
    def plays(limit: int = Query(50, ge=1, le=500), pid: str = Depends(current_player),
              con: sqlite3.Connection = Depends(get_db)):
        return analytics.recent_plays(con, pid, limit)

    @app.get("/api/me/records")
    def my_records(pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        return analytics.records(con, pid)

    @app.get("/api/me/stats/trends")
    def stats_trends(difficulty: str | None = Query(None, max_length=40),
                     min_const: float | None = Query(None, alias="minConst", ge=1, le=15),
                     max_const: float | None = Query(None, alias="maxConst", ge=1, le=15),
                     pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        return analytics.trends(con, pid, difficulty, min_const, max_const)

    @app.get("/api/me/stats/repeats")
    def stats_repeats(min_plays: int = Query(2, alias="minPlays", ge=2, le=50),
                      pid: str = Depends(current_player), con: sqlite3.Connection = Depends(get_db)):
        return analytics.repeats(con, pid, min_plays)

    @app.get("/api/me/recommendations/rating")
    def rec_rating(limit: int = Query(20, ge=1, le=100), pid: str = Depends(current_player),
                   con: sqlite3.Connection = Depends(get_db)):
        """Charts that would raise DX rating most at a target the player can realistically reach."""
        return recommend.rating_recommendations(con, pid, limit)

    @app.get("/api/me/charts/search")
    def chart_search(q: str = Query(..., min_length=1, max_length=100), pid: str = Depends(current_player),
                     con: sqlite3.Connection = Depends(get_db)):
        """Songs matching q with, per chart, the rating, gain and chance at each rank (local data only)."""
        return recommend.search_charts(con, pid, q)

    @app.get("/api/me/recommendations/underperforming")
    def rec_under(limit: int = Query(20, ge=1, le=100), pid: str = Depends(current_player),
                  con: sqlite3.Connection = Depends(get_db)):
        """Charts furthest below the player's own expected score for their constant and difficulty."""
        return recommend.underperforming(con, pid, limit)

    @app.get("/healthz")
    def health():
        return {"ok": True}

    return app


def __getattr__(name):  # lazy `app` so importing the module (e.g. in tests) doesn't read .env
    if name == "app":
        return create_app()
    raise AttributeError(name)
