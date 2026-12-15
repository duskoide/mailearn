import json
import threading
import time
import urllib.parse
from pathlib import Path

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from mailearn import db
from mailearn.app import SESSION_COOKIE, create_app
from mailearn.config import Settings
from mailearn.maishift_client import Maishift
from mailearn.scoring import analyse

FIXTURE = Path(__file__).parent / "fixtures" / "screenshot_example.json"


class FakeMaishift:
    """Minimal stand-in for maishift's OAuth + API, as an httpx transport."""

    def __init__(self):
        self.codes = {}  # code -> player id
        self.refresh_calls = 0
        self.revoked = []
        self.lock = threading.Lock()
        self.valid_refresh = {}  # refresh token -> player id (rotated on use)
        self.disconnected = set()  # players who removed the app on maishift's side
        self.down = False  # simulate a maishift outage

    def disconnect(self, pid):
        self.disconnected.add(pid)
        self.valid_refresh = {k: v for k, v in self.valid_refresh.items() if v != pid}

    def issue(self, pid):
        rt = f"msr_{pid}_{time.time_ns()}"
        self.valid_refresh[rt] = pid
        return {"access_token": f"msa_{pid}", "expires_in": 7200, "refresh_token": rt}

    def handler(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path
        if self.down:
            return httpx.Response(503, json={"error": "unavailable"})
        if path == "/api/oauth/token":
            form = dict(urllib.parse.parse_qsl(req.content.decode()))
            if form["grant_type"] == "authorization_code":
                return httpx.Response(200, json=self.issue(self.codes.pop(form["code"])))
            with self.lock:
                self.refresh_calls += 1
                pid = self.valid_refresh.pop(form["refresh_token"], None)
            if pid is None:
                return httpx.Response(400, json={"error": "invalid_grant"})
            time.sleep(0.05)
            return httpx.Response(200, json=self.issue(pid))
        if path == "/api/oauth/revoke":
            self.revoked.append(dict(urllib.parse.parse_qsl(req.content.decode()))["token"])
            return httpx.Response(200, json={})
        pid = req.headers.get("Authorization", "").removeprefix("Bearer msa_")
        if pid in self.disconnected:
            return httpx.Response(401, json={"error": "invalid_token"})
        if path == "/api/v1/me":
            return httpx.Response(200, json={"playerId": pid, "handle": f"h{pid}", "region": "intl",
                                             "regions": ["intl"],
                                             "profile": {"name": f"N{pid}", "iconUrl": f"https://img.example/{pid}.png"}})
        if path == "/api/v1/me/snapshots":
            return httpx.Response(200, json={"handle": None, "region": "intl", "nextCursor": None,
                                             "snapshots": [{"id": 1, "syncedAt": "2026-12-15T00:00:00Z",
                                                            "rating": 13435, "version": 26}]})
        if path == "/api/v1/me/records":
            return httpx.Response(200, json={"handle": None, "region": "intl", "version": 26,
                                             "syncedAt": "2026-12-15T00:00:00Z", "best": {"new": [1], "old": []},
                                             "records": [{"chartId": 1, "title": "x", "type": "DX",
                                                          "difficulty": "MASTER", "level": "13", "internalLevel": 132,
                                                          "achievement": 1003000, "combo": "PLAYED", "sync": "PLAYED",
                                                          "dxScore": 1, "dxScoreMax": 3, "rating": 290,
                                                          "ratingAccurate": True}]})
        return httpx.Response(404, json={"error": "not_found"})


@pytest.fixture
def env(tmp_path):
    s = Settings(client_id="cid", api_key="key", public_url="http://testserver", db_path=tmp_path / "t.db",
                 token_enc_key=Fernet.generate_key().decode(), background_jobs=False)
    fake = FakeMaishift()
    ms = Maishift(s, transport=httpx.MockTransport(fake.handler))
    app = create_app(s, ms)
    return s, fake, ms, app


def login(app, fake, pid) -> TestClient:
    c = TestClient(app)
    r = c.get("/auth/login", follow_redirects=False)
    state = urllib.parse.parse_qs(urllib.parse.urlparse(r.headers["location"]).query)["state"][0]
    fake.codes[f"code{pid}"] = pid
    r = c.get(f"/auth/callback?code=code{pid}&state={state}", follow_redirects=False)
    assert r.status_code == 302, r.text
    assert c.cookies.get(SESSION_COOKIE)
    return c


def upload_token(c) -> str:
    return c.post("/api/me/upload-token").json()["token"]


def test_scoring_matches_screenshot():
    p = json.loads(FIXTURE.read_text())["plays"][0]
    a = analyse(p["judgments"], p["achievement"], p["dxScore"], p["dxScoreMax"], p["totalCombo"])
    assert a["loss"]["tap"] == pytest.approx(0.66441, abs=1e-5)
    assert a["loss"]["hold"] == pytest.approx(0.04505, abs=1e-5)
    assert a["loss"]["slide"] == 0 and a["loss"]["touch"] is None
    assert a["loss"]["break"] < 1e-4
    assert (a["check_dx_score"], a["check_note_count"], a["check_break_range"]) == (1, 1, 1)


def test_upload_flow_and_cursor(env):
    s, fake, ms, app = env
    c = login(app, fake, "A")
    tok = upload_token(c)
    bot = TestClient(app)  # the bookmarklet: no session cookie
    h = {"Authorization": f"Bearer {tok}", "Origin": "https://maimaidx-eng.com"}
    assert bot.get("/api/plays/cursor", headers=h).json() == {"lastKey": None}
    data = json.loads(FIXTURE.read_text())
    data["source"] = "maimaidx-eng.com"
    r = bot.post("/api/plays", headers=h, content=json.dumps(data))
    assert r.json() == {"imported": 1, "duplicates": 0, "failedChecks": 0, "rejected": []}
    assert r.headers["access-control-allow-origin"] == "https://maimaidx-eng.com"
    assert bot.post("/api/plays", headers=h, content=json.dumps(data)).json()["duplicates"] == 1
    assert bot.get("/api/plays/cursor", headers=h).json()["lastKey"] == data["plays"][0]["key"]
    assert bot.post("/api/plays", headers={"Authorization": "Bearer nope"}, content="{}").status_code == 401
    stats = c.get("/api/me/stats/note-types").json()
    assert stats[0]["noteTypes"]["tap"]["notes"] == 577 and stats[0]["plays"] == 1


def test_cors_only_dxnet(env):
    _, _, _, app = env
    c = TestClient(app)
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
    ok = c.options("/api/plays", headers={**pre, "Origin": "https://maimaidx.jp"})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "https://maimaidx.jp"
    assert "access-control-allow-credentials" not in ok.headers
    bad = c.options("/api/plays", headers={**pre, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_players_isolated_and_delete_cascades(env):
    s, fake, ms, app = env
    a, b = login(app, fake, "A"), login(app, fake, "B")
    tok_a = upload_token(a)
    data = json.loads(FIXTURE.read_text())
    TestClient(app).post("/api/plays", headers={"Authorization": f"Bearer {tok_a}"}, content=json.dumps(data))
    a.post("/api/me/records/refresh")
    assert a.get("/api/me/charts/search", params={"q": "x"}).json() == {"songs": []}  # no charts synced
    assert TestClient(app).get("/api/me/charts/search", params={"q": "x"}).status_code == 401
    me_a = a.get("/api/me").json()
    assert me_a["plays"] == 1 and me_a["name"] == "NA" and me_a["iconUrl"] == "https://img.example/A.png"
    assert b.get("/api/me").json()["plays"] == 0 and b.get("/api/me/plays").json() == []
    assert a.delete("/api/me").json() == {"deleted": True}
    assert fake.revoked  # grant revoked at maishift
    con = db.connect(s.db_path)
    for t in ("plays", "judgments", "play_loss", "records", "sessions", "players"):
        assert con.execute(f"SELECT COUNT(*) FROM {t} WHERE player_id='A'").fetchone()[0] == 0, t
    assert a.get("/api/me").status_code == 401


def test_concurrent_refresh_rotates_once(env):
    s, fake, ms, app = env
    login(app, fake, "A")
    con = db.connect(s.db_path)
    con.execute("UPDATE players SET token_expires_at=0 WHERE player_id='A'")
    results, errors = [], []

    def worker():
        c2 = db.connect(s.db_path)
        try:
            results.append(ms.access_token(c2, "A"))
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and len(results) == 5
    assert fake.refresh_calls == 1
    assert con.execute("SELECT needs_relogin FROM players WHERE player_id='A'").fetchone()[0] == 0


def test_tokens_encrypted_at_rest(env):
    s, fake, ms, app = env
    login(app, fake, "A")
    raw = Path(s.db_path).read_bytes() + (Path(str(s.db_path) + "-wal").read_bytes()
                                          if Path(str(s.db_path) + "-wal").exists() else b"")
    assert b"msa_A" not in raw and b"msr_A" not in raw


def test_oauth_state_mismatch_rejected(env):
    _, fake, _, app = env
    c = TestClient(app)
    c.get("/auth/login", follow_redirects=False)
    fake.codes["x"] = "A"
    assert c.get("/auth/callback?code=x&state=forged", follow_redirects=False).status_code == 400


def test_bad_play_rejected_but_others_stored(env):
    _, fake, _, app = env
    c = login(app, fake, "A")
    tok = upload_token(c)
    data = json.loads(FIXTURE.read_text())
    bad = dict(data["plays"][0], key="bad", track=99)  # invalid track number
    data["plays"].append(bad)
    r = TestClient(app).post("/api/plays", headers={"Authorization": f"Bearer {tok}"}, content=json.dumps(data))
    body = r.json()
    assert r.status_code == 200 and body["imported"] == 1 and body["rejected"][0]["key"] == "bad"


def test_avg_achievement_not_weighted_by_judgment_rows(env):
    _, fake, _, app = env
    c = login(app, fake, "A")
    tok = upload_token(c)
    data = json.loads(FIXTURE.read_text())
    dx = dict(data["plays"][0], track=1, achievement=99.0, chartType="music_dx",
              judgments={**data["plays"][0]["judgments"],
                         "touch": {"critical": 1, "perfect": 0, "great": 0, "good": 0, "miss": 0}})
    data["plays"].append(dx)  # 5 judgment rows vs 4 for the STANDARD play
    TestClient(app).post("/api/plays", headers={"Authorization": f"Bearer {tok}"}, content=json.dumps(data))
    row = c.get("/api/me/stats/note-types").json()[0]
    assert row["plays"] == 2 and row["avgAchievement"] == pytest.approx((100.2905 + 99.0) / 2)


def test_backup_keeps_n(tmp_path):
    from mailearn.cli import backup
    path = tmp_path / "x.db"
    db.init(path)
    for i in range(4):
        backup(path, tmp_path / "bk", keep=2)
        time.sleep(1.05)  # names are second-resolution
    snaps = sorted((tmp_path / "bk").glob("app-*.db"))
    assert len(snaps) == 2
    con = db.connect(snaps[-1])
    assert con.execute("SELECT COUNT(*) FROM charts").fetchone()[0] == 0


def _upload(app, tok, plays):
    data = json.loads(FIXTURE.read_text())
    data["plays"] = plays
    return TestClient(app).post("/api/plays", headers={"Authorization": f"Bearer {tok}"}, content=json.dumps(data))


def test_trends_and_repeats(env):
    s, fake, ms, app = env
    c = login(app, fake, "A")
    tok = upload_token(c)
    base = json.loads(FIXTURE.read_text())["plays"][0]
    con = db.connect(s.db_path)
    con.execute("INSERT INTO charts (region, chart_id, chart_type, difficulty, internal_level, jacket_hash, version)"
                " VALUES ('jp', 7, 'music_standard', 'diff_expert', 12.8, 'jk', 20)")
    p1 = dict(base, jacketHash="jk", playedAt="2026-12-07T20:00:00+09:00")  # Monday
    p2 = dict(base, jacketHash="jk", playedAt="2026-12-14T23:42:00+09:00", achievement=100.4,
              judgments={**base["judgments"], "tap": {"critical": 400, "perfect": 177, "great": 0, "good": 0, "miss": 0}})
    _upload(app, tok, [p1, p2])
    t = c.get("/api/me/stats/trends").json()
    assert [w["weekStart"] for w in t] == ["2026-12-07", "2026-12-14"]
    assert t[0]["noteTypes"]["tap"]["notes"] == 577 and t[1]["noteTypes"]["tap"]["errorRate"] == 0
    r = c.get("/api/me/stats/repeats").json()
    assert len(r) == 1 and r[0]["plays"] == 2 and r[0]["chartId"] == 7
    assert r[0]["errorRateChange"]["tap"] == pytest.approx(-14 / 577)
    assert c.get("/api/me/stats/trends?difficulty=diff_master").json() == []


def test_upload_rate_limited(env):
    _, fake, _, app = env
    c = login(app, fake, "A")
    tok = upload_token(c)
    bot = TestClient(app)
    codes = [bot.get("/api/plays/cursor", headers={"Authorization": f"Bearer {tok}"}).status_code for _ in range(32)]
    assert codes[:30] == [200] * 30 and codes[30:] == [429, 429]


def _player(s, pid):
    con = db.connect(s.db_path)
    try:
        return con.execute("SELECT needs_relogin, relogin_since, access_checked_at FROM players WHERE player_id=?",
                           (pid,)).fetchone()
    finally:
        con.close()


def test_disconnect_on_maishift_is_detected_and_purged(env):
    from mailearn import housekeeping
    s, fake, ms, app = env
    a, b = login(app, fake, "A"), login(app, fake, "B")
    tok = upload_token(a)
    p = json.loads(FIXTURE.read_text())
    assert TestClient(app).post("/api/plays", json=p, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    fake.disconnect("A")
    con = db.connect(s.db_path)
    now = time.time()
    assert housekeeping.check_connections(con, ms, now) == {"checked": 2, "lost": 1, "errors": 0}
    assert _player(s, "A")["needs_relogin"] == 1 and _player(s, "A")["relogin_since"] is not None
    assert _player(s, "B")["needs_relogin"] == 0 and _player(s, "B")["access_checked_at"] is not None
    assert a.get("/api/me").json()["deleteAt"] and b.get("/api/me").json()["deleteAt"] is None
    # checked players aren't checked again within a day
    assert housekeeping.check_connections(con, ms, now + 60) == {"checked": 0, "lost": 0, "errors": 0}
    # grace period: kept for 30 days, then everything is deleted
    assert housekeeping.purge_disconnected(con, now + 29 * 86400) == 0
    assert housekeeping.purge_disconnected(con, now + 31 * 86400) == 1
    assert _player(s, "A") is None and _player(s, "B") is not None
    assert con.execute("SELECT COUNT(*) FROM plays WHERE player_id='A'").fetchone()[0] == 0
    con.close()


def test_login_again_cancels_purge(env):
    from mailearn import housekeeping
    s, fake, ms, app = env
    login(app, fake, "A")
    fake.disconnect("A")
    con = db.connect(s.db_path)
    housekeeping.check_connections(con, ms)
    fake.disconnected.discard("A")
    login(app, fake, "A")  # reconnects from maishift
    assert _player(s, "A")["needs_relogin"] == 0 and _player(s, "A")["relogin_since"] is None
    assert housekeeping.purge_disconnected(con, time.time() + 60 * 86400) == 0
    con.close()


def test_maishift_outage_never_counts_against_players(env):
    from mailearn import housekeeping
    s, fake, ms, app = env
    login(app, fake, "A")
    fake.down = True
    con = db.connect(s.db_path)
    assert housekeeping.check_connections(con, ms) == {"checked": 0, "lost": 0, "errors": 1}
    assert _player(s, "A")["needs_relogin"] == 0 and _player(s, "A")["access_checked_at"] is None
    con.close()


def test_old_database_gets_new_columns(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE players (player_id TEXT PRIMARY KEY, handle TEXT, region TEXT, profile_json TEXT,"
                " access_token_enc TEXT, refresh_token_enc TEXT, token_expires_at REAL,"
                " needs_relogin INTEGER NOT NULL DEFAULT 0, upload_token_hash TEXT UNIQUE, records_synced_at TEXT,"
                " created_at TEXT, updated_at TEXT)")
    old.execute("INSERT INTO players (player_id, needs_relogin) VALUES ('X', 1), ('Y', 0)")
    old.commit()
    old.close()
    db.init(path)
    db.init(path)  # idempotent
    con = db.connect(path)
    rows = {r[0]: r[1] for r in con.execute("SELECT player_id, relogin_since FROM players")}
    assert rows["X"] is not None and rows["Y"] is None  # existing lockouts start their grace period
    con.close()
