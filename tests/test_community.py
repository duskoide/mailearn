import json
import math
import random

from mailearn import community, db, recommend, skill
from mailearn.maishift_client import MaishiftError

from test_recommend import _seed


def counts(lt94=0, aaa=0, s=0, sp=0, ss=0, ssp=0, sss=0, ap=0, sssp=0, app=0, fc=0):
    return {"LT_94": lt94, "AAA": aaa, "S": s, "S_PLUS": sp, "SS": ss, "SS_PLUS": ssp, "SSS": sss,
            "ALL_PERFECT": ap, "SSS_PLUS_WITHOUT_AP": sssp, "ALL_PERFECT_PLUS": app, "FULL_COMBO": fc,
            "FULL_COMBO_PLUS": 0}


def test_bands_and_rank_buckets():
    assert community.band_for(13435) == (13000, 13500)
    assert community.band_for(13700) == (13500, 14000)
    assert community.band_for(14260) == (14250, 14500)
    assert community.band_for(12100) == (13000, 13500)  # below maishift's lowest band
    assert community.band_for(17200) == (16750, 17000)
    assert community.band_for(0) is None
    # Real shape from maishift: a plain AP sits outside the score buckets; FULL_COMBO overlaps them.
    total, above = community.reach_counts(counts(lt94=3, aaa=1, sp=1, ap=1, fc=2))
    assert total == 6
    assert above == {97.0: 2, 98.0: 2, 99.0: 1, 99.5: 1, 100.0: 1, 100.5: 0}


def test_fit_recovers_skill():
    rng = random.Random(1)
    obs = []
    for _ in range(600):  # charts of mixed difficulty; this player is 1.0 logit above the band
        for b in sorted(rng.uniform(-3, 3) for _ in range(3)):
            d = rng.choice(["diff_expert", "diff_master"])
            true = 1.0 + (-1.0 if d == "diff_master" else 0.0)
            obs.append((d, b, int(rng.random() < skill.sigmoid(true - b))))
    s = skill.fit(obs)
    assert abs(s.logit("diff_expert") - 1.0) < 0.35
    assert s.logit("diff_expert") - s.logit("diff_master") > 0.5  # weaker on MASTER, found
    assert skill.fit([]).theta == 0.0  # no evidence: the band average


def test_fit_finds_constant_curve():
    rng = random.Random(2)
    obs = []
    for _ in range(400):  # charts 12.0-14.0; strong around 13.0-13.4, weak from 13.8 up
        const = round(rng.uniform(12.0, 14.0), 1)
        true = 1.0 if 13.0 <= const <= 13.4 else -1.0 if const >= 13.8 else 0.0
        for b in sorted(rng.uniform(-3, 3) for _ in range(3)):
            obs.append(("diff_master", b, int(rng.random() < skill.sigmoid(true - b)), const))
    s = skill.fit(obs)
    at = lambda c: s.logit("diff_master", c)
    assert at(13.2) - at(13.9) > 1.0 and at(13.2) - at(12.5) > 0.4  # shape found (shrunk, by design)
    # far beyond the data the curve returns to the overall level instead of extrapolating
    assert abs(at(15.0) - s.logit("diff_master")) < 0.1
    assert at(16.0) == at(15.0) and s.logit("diff_master") == s.logit("diff_master", None)


def _store(con, band, chart_id, c):
    total = sum(v for k, v in c.items() if k not in ("FULL_COMBO", "FULL_COMBO_PLUS"))
    con.execute("INSERT OR REPLACE INTO chart_stats VALUES (?,?,?,?,?,?,?,?)",
                ("intl", band[0], band[1], chart_id, total, 0, json.dumps(c), 0))


def _band_like_player(con, band):
    """Stats where the band scores about what the seeded player does, chart by chart."""
    for r in con.execute("SELECT chart_id, achievement FROM records WHERE player_id='P'").fetchall():
        a = r["achievement"]
        # 100 players around the player's best: 40 a rank below, 40 at it, 20 a rank above
        keys = ["LT_94", "AAA", "S", "S_PLUS", "SS", "SS_PLUS", "SSS", "SSS_PLUS_WITHOUT_AP"]
        starts = [0, 94, 97, 98, 99, 99.5, 100, 100.5]
        i = max(j for j, t in enumerate(starts) if a >= t)
        c = counts()
        c[keys[max(i - 1, 0)]] += 40
        c[keys[i]] += 40
        c[keys[min(i + 1, len(keys) - 1)]] += 20
        _store(con, band, r["chart_id"], c)


def test_community_ranks_by_chance(tmp_path):
    path = tmp_path / "c.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    total = con.execute("SELECT SUM(rating) FROM records WHERE in_best IS NOT NULL").fetchone()[0]
    band = community.band_for(total)
    before = recommend.rating_recommendations(con, "P", 100)
    assert before["model"]["community"] is None
    assert any(i["chartId"] == 999 for i in before["items"])  # own-curve rule suggests the unplayed chart

    _band_like_player(con, band)
    _store(con, band, 999, counts(lt94=95, aaa=5))  # nobody in the band gets S on it
    rec = recommend.rating_recommendations(con, "P", 100)
    m = rec["model"]["community"]
    assert m["band"] == list(band) and m["charts"] == 76
    assert all(i["chartId"] != 999 for i in rec["items"])  # community says it is out of reach
    exp = [i["expectedGain"] for i in rec["items"] if i["played"]]
    assert exp == sorted(exp, reverse=True)
    for i in rec["items"]:
        assert i["chance"] is not None and 0.15 <= i["chance"] <= 1
        assert math.isclose(i["expectedGain"], round(i["chance"] * i["gain"], 2))


def test_chance_is_conditional_on_current_best(tmp_path):
    comm = recommend.Community((13000, 13500), {1: (100, {97.0: 80, 98.0: 60, 99.0: 30, 99.5: 15,
                                                           100.0: 5, 100.5: 1})}, skill.Skill())
    assert comm.chance(1, "diff_master", 99.5, 99.9) > comm.chance(1, "diff_master", 99.5, 99.1)
    cold = comm.chance(1, "diff_master", 99.5, None)
    warm = comm.chance(1, "diff_master", 99.5, 99.2)  # already SS: only SS -> SS+ is left
    assert cold < 0.2 < warm <= 1


class StubMaishift:
    def __init__(self, fail_first=False):
        self.calls, self.fail_first = [], fail_first

    def level_charts(self, region, level, band):
        self.calls.append(level)
        if self.fail_first and len(self.calls) == 1:
            raise MaishiftError(429, "slow down", 2)
        return {"charts": [{"chartId": level, "players": 9, "suppressed": False, "counts": counts(s=9)},
                           {"chartId": level + 1000, "players": 3, "suppressed": True, "counts": None}]}


def test_sync_band_paces_and_retries(tmp_path):
    path = tmp_path / "s.db"
    db.init(path)
    con = db.connect(path)
    for cid, const in ((1, 12.5), (2, 12.5), (3, 13.4), (4, 11.0)):
        con.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("intl", cid, cid, "t", "", "", "music_dx", "diff_master", "x", const, "official", 20, "j"))
    con.execute("INSERT INTO players (player_id, handle, region) VALUES ('P','h','intl')")
    con.execute("INSERT INTO records (player_id, region, chart_id, rating, in_best) VALUES ('P','intl',1,13435,'old')")
    assert community.bands_needed(con, now=0) == [("intl", (13000, 13500))]
    slept, ms = [], StubMaishift(fail_first=True)
    assert community.sync_band(con, ms, "intl", (13000, 13500), sleep=slept.append) == 4
    assert ms.calls == [125, 125, 134]  # 11.0 is below the fetched range; 429 retried once
    assert slept == [2, 7.5]
    assert set(community.load(con, "intl", (13000, 13500), min_players=5)) == {125, 134}
    assert community.bands_needed(con) == []


def test_empty_tail_is_extrapolated_not_flat():
    # Nobody in the band has SS: SS -> SSS+ must not look as easy as staying at SS.
    comm = recommend.Community((13000, 13500), {1: (33, {97.0: 12, 98.0: 3, 99.0: 0, 99.5: 0,
                                                          100.0: 0, 100.5: 0})}, skill.Skill(theta=0.3))
    b = comm.bs[1]
    assert all(b[x] < b[y] for x, y in zip(list(b), list(b)[1:]))
    assert comm.chance(1, "diff_master", 100.5, 99.3) < 0.2


def test_search_charts(tmp_path):
    path = tmp_path / "s.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    band = community.band_for(con.execute("SELECT SUM(rating) FROM records WHERE in_best IS NOT NULL").fetchone()[0])
    _band_like_player(con, band)
    # song1 gets a BASIC chart without a constant-range stat, plus a same-titled chart in another region
    con.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("intl", 5001, 1, "song1", "", "", "music_dx", "diff_basic", "5", 5.0, "official", 20, "j1"))
    con.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("jp", 7001, 1, "song1", "", "", "music_dx", "diff_expert", "12", 12.0, "official", 20, "j1"))

    res = recommend.search_charts(con, "P", "song1")
    titles = [s["title"] for s in res["songs"]]
    assert titles[0] == "song1" and set(titles) == {"song1", *(f"song1{i}" for i in range(0, 10))}
    charts = res["songs"][0]["charts"]
    assert [c["chartId"] for c in charts] == [5001, 1]  # intl only, BASIC before EXPERT
    basic, expert = charts
    assert all(s["chance"] is None for s in basic["ladder"])  # no stats: no invented chance
    assert expert["achievement"] is not None
    unreached = [s for s in expert["ladder"] if not s["reached"]]
    assert unreached and all(0 <= s["chance"] <= 1 for s in unreached)
    assert all(s["chance"] is None for s in expert["ladder"] if s["reached"])

    # gains match what the recommendations tab says for the same chart
    rec = {i["chartId"]: i for i in recommend.rating_recommendations(con, "P", 100)["items"]}
    for song in res["songs"]:
        for c in song["charts"]:
            if c["chartId"] in rec:
                assert c["ladder"] == [dict(s, chance=c2["chance"]) for s, c2 in zip(rec[c["chartId"]]["ladder"], c["ladder"])]

    assert recommend.search_charts(con, "P", "%")["songs"] == []  # LIKE wildcards are literal
    assert recommend.search_charts(con, "P", "  ")["songs"] == []

    # a player with no records still gets ratings per rank, gains against empty pools, no chances
    con.execute("INSERT INTO players (player_id, handle, region) VALUES ('Q', 'q', 'intl')")
    other = recommend.search_charts(con, "Q", "song1")["songs"][0]["charts"][1]
    assert other["achievement"] is None and all(s["gain"] == s["rating"] and s["chance"] is None for s in other["ladder"])
