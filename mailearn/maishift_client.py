"""maishift API client: OAuth (PKCE), token refresh with per-player locking, records, charts."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
import threading
import time
import urllib.parse

import httpx
from cryptography.fernet import Fernet, InvalidToken

from .config import Settings

SCOPES = "profile records history offline.access"
TYPE = {"DX": "music_dx", "STANDARD": "music_standard"}


def diff_code(d: str) -> str:  # "RE_MASTER" -> "diff_remaster"
    return "diff_" + d.lower().replace("_", "")


class MaishiftError(Exception):
    def __init__(self, status: int, detail: str, retry_after: float | None = None):
        super().__init__(f"maishift {status}: {detail}")
        self.status, self.detail, self.retry_after = status, detail, retry_after


class ReloginRequired(Exception):
    pass


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


class Maishift:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.s = settings
        self.http = httpx.Client(
            base_url=settings.maishift_url, timeout=60, transport=transport,
            headers={"User-Agent": "mailearn/0.1", "X-API-Key": settings.api_key},
        )
        self._fernet = Fernet(settings.token_enc_key.encode()) if settings.token_enc_key else None
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    # ---- token encryption ------------------------------------------------
    def enc(self, value: str | None) -> str | None:
        if value is None:
            return None
        if not self._fernet:
            raise RuntimeError("TOKEN_ENC_KEY is not set")
        return self._fernet.encrypt(value.encode()).decode()

    def dec(self, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            return self._fernet.decrypt(value.encode()).decode()  # type: ignore[union-attr]
        except (InvalidToken, AttributeError):
            return None

    # ---- HTTP ------------------------------------------------------------
    def _send(self, method: str, path: str, **kw) -> dict:
        r = self.http.request(method, path, **kw)
        if r.status_code >= 400:
            retry = r.headers.get("Retry-After")
            try:
                detail = r.json().get("error", r.text[:200])
            except ValueError:
                detail = r.text[:200]
            raise MaishiftError(r.status_code, str(detail), float(retry) if retry else None)
        return r.json() if r.content else {}

    def authorize_url(self, state: str, challenge: str) -> str:
        return f"{self.s.maishift_url}/oauth/authorize?" + urllib.parse.urlencode({
            "response_type": "code", "client_id": self.s.client_id, "redirect_uri": self.s.redirect_uri,
            "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        })

    def exchange_code(self, code: str, verifier: str) -> dict:
        return self._send("POST", "/api/oauth/token", data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": self.s.redirect_uri,
            "code_verifier": verifier, "client_id": self.s.client_id,
        })

    def me(self, access_token: str) -> dict:
        return self._send("GET", "/api/v1/me", headers={"Authorization": f"Bearer {access_token}"})

    def revoke(self, token: str) -> None:
        try:
            self._send("POST", "/api/oauth/revoke", data={"token": token, "client_id": self.s.client_id})
        except (MaishiftError, httpx.HTTPError):
            pass  # best effort; local data is deleted regardless

    # ---- tokens ----------------------------------------------------------
    def save_tokens(self, con: sqlite3.Connection, player_id: str, tok: dict) -> None:
        expires = time.time() + int(tok.get("expires_in", 7200)) - 60
        con.execute(
            "UPDATE players SET access_token_enc=?, refresh_token_enc=COALESCE(?, refresh_token_enc),"
            " token_expires_at=?, needs_relogin=0, relogin_since=NULL, updated_at=CURRENT_TIMESTAMP"
            " WHERE player_id=?",
            (self.enc(tok["access_token"]), self.enc(tok.get("refresh_token")), expires, player_id),
        )

    def _lock(self, player_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(player_id, threading.Lock())

    def access_token(self, con: sqlite3.Connection, player_id: str) -> str:
        """A valid access token, refreshing (serialised per player) when expired.

        maishift rotates refresh tokens, so two concurrent refreshes would invalidate each other.
        """
        def current():
            return con.execute(
                "SELECT access_token_enc, refresh_token_enc, token_expires_at, needs_relogin"
                " FROM players WHERE player_id=?", (player_id,)).fetchone()

        row = current()
        if row is None or row["needs_relogin"]:
            raise ReloginRequired
        if time.time() < (row["token_expires_at"] or 0):
            return self.dec(row["access_token_enc"]) or self._relogin(con, player_id)
        with self._lock(player_id):
            row = current()  # another request may have refreshed while we waited
            if time.time() < (row["token_expires_at"] or 0):
                return self.dec(row["access_token_enc"]) or self._relogin(con, player_id)
            refresh = self.dec(row["refresh_token_enc"])
            if not refresh:
                self._relogin(con, player_id)
            try:
                tok = self._send("POST", "/api/oauth/token", data={
                    "grant_type": "refresh_token", "refresh_token": refresh, "client_id": self.s.client_id,
                })
            except MaishiftError as e:
                if e.status in (400, 401, 403):
                    self._relogin(con, player_id)
                raise
            self.save_tokens(con, player_id, tok)  # persist rotated refresh token before use
            return tok["access_token"]

    def _relogin(self, con: sqlite3.Connection, player_id: str):
        con.execute("UPDATE players SET needs_relogin=1, relogin_since=COALESCE(relogin_since, ?)"
                    " WHERE player_id=?", (time.time(), player_id))
        raise ReloginRequired

    def check_connection(self, con: sqlite3.Connection, player_id: str) -> bool:
        """Whether maishift still lets us read this player (5 units of their own /me budget).

        False means the grant was revoked or expired: the player is marked as needing to log in
        again. Network errors, rate limits and maishift outages raise instead, so they never
        count against the player.
        """
        try:
            try:
                self.me(self.access_token(con, player_id))
            except MaishiftError as e:
                if e.status != 401:
                    raise
                # An unexpired access token was rejected: confirm with a refresh, which fails
                # (and marks the player) if the grant itself is gone.
                con.execute("UPDATE players SET token_expires_at=0 WHERE player_id=?", (player_id,))
                self.me(self.access_token(con, player_id))
        except ReloginRequired:
            return False
        con.execute("UPDATE players SET access_checked_at=? WHERE player_id=?", (time.time(), player_id))
        return True

    # ---- data ------------------------------------------------------------
    def refresh_records(self, con: sqlite3.Connection, player_id: str, force: bool = False) -> dict:
        """Pull /me/records only when maishift has a newer sync (2 units vs 10)."""
        auth = {"Authorization": f"Bearer {self.access_token(con, player_id)}"}
        snaps = self._send("GET", "/api/v1/me/snapshots", headers=auth, params={"limit": 1})
        latest = snaps["snapshots"][0]["syncedAt"] if snaps["snapshots"] else None
        held = con.execute("SELECT records_synced_at FROM players WHERE player_id=?", (player_id,)).fetchone()[0]
        if not force and latest and latest == held:
            return {"updated": False, "syncedAt": latest}

        data = self._send("GET", "/api/v1/me/records", headers=auth)
        best = data.get("best") or {}
        tag = {c: "new" for c in best.get("new", [])} | {c: "old" for c in best.get("old", [])}
        con.execute("BEGIN")
        con.execute("DELETE FROM records WHERE player_id=? AND region=?", (player_id, data["region"]))
        con.executemany(
            "INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(player_id, data["region"], r["chartId"], r["title"], TYPE.get(r["type"], r["type"]),
              diff_code(r["difficulty"]), r["level"], r["internalLevel"] / 10, r["achievement"] / 10000,
              r["combo"], r["sync"], r["dxScore"], r["dxScoreMax"], r["rating"], int(r["ratingAccurate"]),
              tag.get(r["chartId"])) for r in data["records"]],
        )
        con.execute("UPDATE players SET records_synced_at=?, region=? WHERE player_id=?",
                    (data.get("syncedAt"), data["region"], player_id))
        con.execute("COMMIT")
        return {"updated": True, "syncedAt": data.get("syncedAt"), "records": len(data["records"])}

    def level_charts(self, region: str, internal_level: int, band: tuple[int, int]) -> dict:
        """Aggregate rank counts of one rating band on every chart of one constant (x10). 15 units."""
        return self._send("GET", "/api/v1/stats/level-charts", params={
            "region": region, "internalLevel": internal_level, "rating": f"{band[0]}-{band[1]}"})

    def sync_charts(self, con: sqlite3.Connection, region: str) -> int:
        """Store every chart of a region (10 units). Run at most daily per region."""
        import re

        data = self._send("GET", "/api/v1/songs", params={"region": region})
        rows = []
        for s in data["songs"]:
            m = re.search(r"/img/Music/([^/?#]+)\.", s.get("jacketUrl") or "")
            for c in s["charts"]:
                il = c.get("internalLevel")
                rows.append((region, c["id"], s["id"], s["title"], s.get("artist"), s.get("genre"),
                             TYPE.get(s["type"], s["type"]), diff_code(c["difficulty"]), c.get("level"),
                             il / 10 if il is not None else None, c.get("internalLevelSource"),
                             s.get("version"), m.group(1) if m else None))
        con.execute("BEGIN")
        con.execute("DELETE FROM charts WHERE region=?", (region,))
        con.executemany("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (f"charts_synced:{region}", str(time.time())))
        con.execute("COMMIT")
        return len(rows)
