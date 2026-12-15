"""maishift OAuth (authorization code + PKCE) and record download, for one or more players.

Usage:
    python maishift.py login      # opens a browser; the player approves mailearn on maishift
    python maishift.py players    # list players who have authorized this app
    python maishift.py records    # download every authorized player's best-score records

Setup (once, on the maishift developer page):
  * your maishift profile must be public (maishift requires it for OAuth apps)
  * add the redirect URL  http://localhost:8765/callback
  * .env must contain CLIENT_ID and MAISHIFT_API_KEY

Tokens are stored in data/tokens.json (git-ignored), keyed by the app-specific playerId.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

from ingest import DB_PATH, connect, load_env

SITE = "https://maimai.shiftpsh.com"
REDIRECT_PORT = 8765
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}/callback"
SCOPES = "profile records history offline.access"
TOKENS = DB_PATH.parent / "tokens.json"
UA = "mailearn/0.1"

RECORD_SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    player_id TEXT PRIMARY KEY,     -- maishift's per-app player id (stable; handles can change)
    handle TEXT, region TEXT, profile_json TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS records (
    player_id TEXT REFERENCES players(player_id), region TEXT, chart_id INTEGER,
    title TEXT, chart_type TEXT, difficulty TEXT, level TEXT, internal_level REAL,
    achievement REAL,               -- percent, e.g. 100.5
    combo TEXT, sync TEXT, dx_score INTEGER, dx_score_max INTEGER,
    rating INTEGER, rating_accurate INTEGER, in_best TEXT, synced_at TEXT,
    PRIMARY KEY (player_id, region, chart_id)
);
"""


def _env() -> tuple[str, str]:
    env = load_env()
    cid, key = env.get("CLIENT_ID"), env.get("MAISHIFT_API_KEY")
    if not cid or not key:
        sys.exit("CLIENT_ID and MAISHIFT_API_KEY must be set in .env")
    return cid, key


def _load_tokens() -> dict:
    return json.loads(TOKENS.read_text()) if TOKENS.exists() else {}


def _save_tokens(tokens: dict) -> None:
    TOKENS.parent.mkdir(exist_ok=True)
    TOKENS.write_text(json.dumps(tokens, indent=1))
    os.chmod(TOKENS, 0o600)


def _request(url: str, *, headers: dict, data: dict | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    hdrs = {"User-Agent": UA, **headers}
    if body is not None:
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise SystemExit(f"{e.code} from {url}: {detail}") from None


def _token_call(params: dict) -> dict:
    cid, key = _env()
    return _request(f"{SITE}/api/oauth/token", headers={"X-API-Key": key}, data={"client_id": cid, **params})


def _store_token(tok: dict) -> dict:
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 7200)) - 60
    return tok


def login() -> None:
    cid, _ = _env()
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    url = f"{SITE}/oauth/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": cid, "redirect_uri": REDIRECT_URI, "scope": SCOPES,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
    })

    result: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if not self.path.startswith("/callback"):
                self.send_response(404); self.end_headers(); return
            result.update({k: v[0] for k, v in q.items()})
            ok = "code" in q and q.get("state", [""])[0] == state
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "mailearn is connected. You can close this tab." if ok else "Authorization failed or was denied."
            self.wfile.write(f"<p>{msg}</p>".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", REDIRECT_PORT), Handler)
    print("Opening the maishift authorization page. If it doesn't open, visit:\n" + url)
    webbrowser.open(url)
    srv.timeout = 300
    deadline = time.time() + 300
    while "code" not in result and "error" not in result and time.time() < deadline:
        srv.handle_request()
    srv.server_close()

    if result.get("state") != state or "code" not in result:
        sys.exit(f"authorization failed: {result.get('error', 'no code received')}")

    tok = _store_token(_token_call({
        "grant_type": "authorization_code", "code": result["code"],
        "redirect_uri": REDIRECT_URI, "code_verifier": verifier,
    }))
    me = _api("/me", tok["access_token"])
    pid = str(me.get("playerId") or me.get("id"))
    tokens = _load_tokens()
    tokens[pid] = {**tok, "handle": me.get("handle")}
    _save_tokens(tokens)
    con = _db()
    con.execute(
        "INSERT OR REPLACE INTO players VALUES (?,?,?,?,CURRENT_TIMESTAMP)",
        (pid, me.get("handle"), me.get("region"), json.dumps(me, ensure_ascii=False)),
    )
    con.commit()
    print(f"connected player {me.get('handle') or pid}")


def _access_token(pid: str, tokens: dict) -> str:
    tok = tokens[pid]
    if time.time() >= tok.get("expires_at", 0):
        if not tok.get("refresh_token"):
            sys.exit(f"token for {pid} expired and has no refresh token; run login again")
        new = _store_token(_token_call({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]}))
        tokens[pid] = {**tok, **new}  # refresh tokens rotate: keep the new one
        _save_tokens(tokens)
    return tokens[pid]["access_token"]


def _api(path: str, access_token: str, **params) -> dict:
    _, key = _env()
    qs = ("?" + urllib.parse.urlencode(params)) if params else ""
    return _request(f"{SITE}/api/v1{path}{qs}", headers={"X-API-Key": key, "Authorization": f"Bearer {access_token}"})


def _db() -> sqlite3.Connection:
    con = connect()
    con.executescript(RECORD_SCHEMA)
    return con


def fetch_records() -> None:
    tokens = _load_tokens()
    if not tokens:
        sys.exit("no authorized players; run: python maishift.py login")
    con = _db()
    for pid in list(tokens):
        data = _api("/me/records", _access_token(pid, tokens))
        best = data.get("best") or {}
        tag = {cid: "new" for cid in best.get("new", [])} | {cid: "old" for cid in best.get("old", [])}
        con.execute("DELETE FROM records WHERE player_id=? AND region=?", (pid, data["region"]))
        for r in data["records"]:
            con.execute(
                "INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, data["region"], r["chartId"], r["title"],
                 {"DX": "music_dx", "STANDARD": "music_standard"}[r["type"]],
                 "diff_" + r["difficulty"].lower().replace("_", ""), r["level"], r["internalLevel"] / 10,
                 r["achievement"] / 10000, r["combo"], r["sync"], r["dxScore"], r["dxScoreMax"],
                 r["rating"], int(r["ratingAccurate"]), tag.get(r["chartId"]), data.get("syncedAt")),
            )
        con.commit()
        print(f"{tokens[pid].get('handle') or pid}: {len(data['records'])} records "
              f"(region {data['region']}, synced {data.get('syncedAt')})")


def players() -> None:
    for pid, t in _load_tokens().items():
        print(pid, t.get("handle"), "refreshable" if t.get("refresh_token") else "no refresh token")


if __name__ == "__main__":
    cmds = {"login": login, "records": fetch_records, "players": players}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
