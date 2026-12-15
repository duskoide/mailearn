import pytest

from mailearn import db, recommend
from mailearn.recommend import chart_rating, fit_curve


@pytest.mark.parametrize("const,ach,ap,expected", [
    (13.0, 100.5, False, 292),   # SSS+: 13.0 * 100.5 * 22.4 / 100 = 292.656
    (13.0, 100.5, True, 293),    # AP bonus
    (12.9, 99.0, False, 265),    # SS 20.8
    (12.9, 98.9999, False, 263), # just-under-SS special coefficient 20.6
    (13.5, 97.0, False, 261),    # S 20.0
    (14.0, 101.0, False, 315),   # capped at 100.5
])
def test_chart_rating(const, ach, ap, expected):
    assert chart_rating(const, ach, ap) == expected


def test_curve_is_nonincreasing_and_extrapolates_down():
    pts = [(12.0 + i * 0.05, 99.5 - i * 0.1 + (0.8 if i % 7 == 0 else 0)) for i in range(40)]
    c = fit_curve(pts)
    assert all(a >= b for a, b in zip(c.ys, c.ys[1:]))
    assert c(c.xs[-1] + 1.0) < c(c.xs[-1])


def _seed(con, pid="P"):
    con.execute("INSERT INTO players (player_id, handle, region) VALUES (?,?,?)", (pid, "h", "intl"))
    rows, cid = [], 0
    # 60 old-version EXPERT charts 12.0-13.4, scoring a smooth decline; 15 new-version ones.
    for i in range(75):
        cid += 1
        const = round(12.0 + (i % 15) * 0.1, 1)
        version = 26 if i >= 60 else 20
        ach = round(100.3 - (const - 12.0) * 2.0, 4)
        con.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("intl", cid, cid, f"song{cid}", "", "", "music_dx", "diff_expert", "x", const,
                     "community", version, f"j{cid}"))
        rows.append((pid, "intl", cid, f"song{cid}", "music_dx", "diff_expert", "x", const, ach,
                     "PLAYED", "PLAYED", 0, 0, chart_rating(const, ach), 1, None))
    # mark best pools by rating
    rows.sort(key=lambda r: -r[13])
    new = [r for r in rows if r[2] > 60][:15]
    old = [r for r in rows if r[2] <= 60][:35]
    for r in rows:
        tag = "new" if r in new else "old" if r in old else None
        con.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (*r[:15], tag))
    # one unplayed old-version chart in range, one far underperforming record
    con.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("intl", 999, 999, "unplayed", "", "", "music_dx", "diff_expert", "13", 13.3,
                 "community", 26, "j999"))  # new pool: S at 13.3 = 258 > new floor 254
    con.execute("UPDATE records SET achievement=93.0 WHERE player_id=? AND chart_id=5", (pid,))


def test_recommendations(tmp_path):
    path = tmp_path / "r.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    rec = recommend.rating_recommendations(con, "P", 100)
    assert rec["pools"]["new"]["count"] == 15 and rec["pools"]["old"]["count"] == 35
    assert all(i["gain"] > 0 for i in rec["items"])
    for played in (True, False):  # each group sorted by gain; played charts come first
        gains = [i["gain"] for i in rec["items"] if i["played"] == played]
        assert gains == sorted(gains, reverse=True)
    flags = [i["played"] for i in rec["items"]]
    assert flags == sorted(flags, reverse=True)
    unplayed = [i for i in rec["items"] if not i["played"]]
    assert unplayed and unplayed[0]["chartId"] == 999 and unplayed[0]["pool"] == "new"
    assert unplayed[0]["gain"] == 258 - rec["pools"]["new"]["floor"]
    for i in rec["items"]:  # recomputed rating at the target is consistent
        assert i["ratingAtTarget"] == chart_rating(i["internalLevel"], i["targetAchievement"])

    under = recommend.underperforming(con, "P", 10)
    all_items = under["items"] + under["neglected"]
    assert all_items[0]["chartId"] == 5 or under["neglected"][0]["chartId"] == 5
    assert all(i["residual"] <= -0.5 for i in under["items"])


def test_other_player_sees_nothing(tmp_path):
    path = tmp_path / "r.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    con.execute("INSERT INTO players (player_id) VALUES ('Q')")
    assert recommend.rating_recommendations(con, "Q")["items"] == []
    assert recommend.underperforming(con, "Q")["items"] == []


def test_rank_ladder(tmp_path):
    path = tmp_path / "r.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    rec = recommend.rating_recommendations(con, "P", 100)
    floors = {k: rec["pools"][k]["floor"] for k in ("new", "old")}
    for i in rec["items"]:
        lad = i["ladder"]
        assert [s["rank"] for s in lad] == ["S", "S+", "SS", "SS+", "SSS", "SSS+"]
        target = next(s for s in lad if s["rank"] == i["targetRank"])
        assert target["gain"] == i["gain"]  # the recommended rank agrees with its ladder cell
        for s in lad:
            assert s["rating"] == chart_rating(i["internalLevel"], s["achievement"])
            if i["achievement"] is not None and i["achievement"] >= s["achievement"]:
                assert s["reached"] and s["gain"] == 0
            elif i["inBest"]:
                assert s["gain"] == max(0, s["rating"] - i["ratingNow"])
            else:
                assert s["gain"] == max(0, s["rating"] - floors[i["pool"]])
        gains = [s["gain"] for s in lad if not s["reached"]]
        assert gains == sorted(gains)  # higher rank never gains less

    under = recommend.underperforming(con, "P", 10)
    neg = under["neglected"]
    assert neg and neg[0]["chartId"] == 5  # 93.0% on a 12.4: far below the curve
    assert len(neg[0]["ladder"]) == 6 and not any(s["reached"] for s in neg[0]["ladder"])


def test_close_to_own_best_counts_even_above_usual(tmp_path):
    """A chart played well above the usual curve is still recommended when the next rank is close."""
    path = tmp_path / "r.db"
    db.init(path)
    con = db.connect(path)
    _seed(con)
    # chart 15 is 13.4 (usual ~97.5); a 99.8 best is 0.2 from SSS but 2.5 above usual
    con.execute("UPDATE records SET achievement=99.8, rating=? WHERE player_id='P' AND chart_id=15",
                (chart_rating(13.4, 99.8),))
    rec = recommend.rating_recommendations(con, "P", 200)
    item = next(i for i in rec["items"] if i["chartId"] == 15)
    assert item["targetRank"] == "SSS" and item["reach"] == "close"
    assert abs(item["need"] - 0.2) < 1e-6
    key = lambda i: (-i["gain"], i["effort"] if i["effort"] is not None else 99)
    played = [key(i) for i in rec["items"] if i["played"]]
    assert played == sorted(played)
    assert len([i for i in rec["items"] if not i["played"]]) <= recommend.UNPLAYED_LIMIT


def test_near_max_steps_are_not_close():
    # +0.2 at 98.8 is 9% of the lost score; +0.2 at 100.3 is 29%; +0.3 at 100.2 is 37%
    assert recommend.effort(98.8, 99.0) < 0.1
    assert recommend.effort(100.3, 100.5) <= recommend.CLOSE_SHARE
    assert recommend.effort(100.2, 100.5) > recommend.CLOSE_SHARE
