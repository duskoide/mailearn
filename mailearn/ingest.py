"""Store collector uploads: validate, rebuild keys server-side, recompute losses."""

from __future__ import annotations

import sqlite3
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .db import region_of_source
from .scoring import JUDGMENTS, NOTE_TYPES, analyse, play_key

Short = Field(default=None, max_length=200)


class JudgmentRow(BaseModel):
    critical: int = Field(ge=0, le=5000)
    perfect: int = Field(ge=0, le=5000)
    great: int = Field(ge=0, le=5000)
    good: int = Field(ge=0, le=5000)
    miss: int = Field(ge=0, le=5000)


class Play(BaseModel):
    playedAt: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00$")
    track: int = Field(ge=1, le=10)
    title: str = Field(min_length=1, max_length=300)
    chartType: str | None = Field(default=None, max_length=40)
    difficulty: str | None = Field(default=None, max_length=40)
    level: str | None = Field(default=None, max_length=10)
    jacketHash: str | None = Field(default=None, max_length=64)
    achievement: float | None = Field(default=None, ge=0, le=101)
    dxScore: int | None = Field(default=None, ge=0, le=20000)
    dxScoreMax: int | None = Field(default=None, ge=0, le=20000)
    comboFlag: str | None = Field(default=None, max_length=40)
    syncFlag: str | None = Field(default=None, max_length=40)
    achievementNewRecord: bool = False
    dxScoreNewRecord: bool = False
    fast: int | None = Field(default=None, ge=0, le=10000)
    late: int | None = Field(default=None, ge=0, le=10000)
    maxCombo: int | None = Field(default=None, ge=0, le=10000)
    totalCombo: int | None = Field(default=None, ge=0, le=10000)
    maxSync: int | None = Field(default=None, ge=0, le=100000)
    totalSync: int | None = Field(default=None, ge=0, le=100000)
    rating: int | None = Field(default=None, ge=0, le=40000)
    ratingDelta: int | None = Field(default=None, ge=-40000, le=40000)
    place: str | None = Short  # accepted from old collectors but never stored
    judgments: dict[Literal["tap", "hold", "slide", "touch", "break"], JudgmentRow | None] = {}


class Upload(BaseModel):
    source: str = Field(max_length=100)
    collectorVersion: int = 1
    plays: list[Play] = Field(max_length=100)
    failures: list[dict] = Field(default=[], max_length=100)
    rejected: list[dict] = []  # filled by parse_upload, not by the client


def parse_upload(raw: dict) -> Upload:
    """Validate each play on its own, so one odd play can't block every future upload."""
    plays, rejected = [], []
    for p in (raw.get("plays") or [])[:100]:
        try:
            plays.append(Play.model_validate(p))
        except ValidationError as e:
            key = p.get("key") if isinstance(p, dict) else None
            rejected.append({"key": str(key)[:400], "error": e.errors()[0]["msg"]})
    return Upload.model_validate({**raw, "plays": plays, "rejected": rejected})


def store_plays(con: sqlite3.Connection, player_id: str, up: Upload) -> dict:
    region = region_of_source(up.source)
    new = dup = failed_checks = 0
    con.execute("BEGIN")
    try:
        for p in up.plays:
            key = play_key(p.playedAt, p.track, p.title, p.chartType, p.difficulty)
            if con.execute("SELECT 1 FROM plays WHERE player_id=? AND key=?", (player_id, key)).fetchone():
                dup += 1
                continue
            con.execute(
                "INSERT INTO plays (player_id, key, source, region, played_at, track, title, chart_type,"
                " difficulty, level, jacket_hash, achievement, dx_score, dx_score_max, combo_flag, sync_flag,"
                " ach_new_record, dx_new_record, fast, late, max_combo, total_combo, max_sync, total_sync,"
                " rating, rating_delta, place) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (player_id, key, up.source, region, p.playedAt, p.track, p.title, p.chartType, p.difficulty,
                 p.level, p.jacketHash, p.achievement, p.dxScore, p.dxScoreMax, p.comboFlag, p.syncFlag,
                 int(p.achievementNewRecord), int(p.dxScoreNewRecord), p.fast, p.late, p.maxCombo,
                 p.totalCombo, p.maxSync, p.totalSync, p.rating, p.ratingDelta, None),
            )
            judg = {t: (row.model_dump() if row else None) for t, row in p.judgments.items()}
            for t, row in judg.items():
                if row:
                    con.execute("INSERT INTO judgments VALUES (?,?,?,?,?,?,?,?)",
                                (player_id, key, t, *(row[c] for c in JUDGMENTS)))
            a = analyse(judg, p.achievement, p.dxScore, p.dxScoreMax, p.totalCombo)
            con.execute(
                "INSERT INTO play_loss VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (player_id, key, *(a["loss"][t] for t in NOTE_TYPES), a["total_notes"],
                 a["check_dx_score"], a["check_note_count"], a["check_break_range"]),
            )
            if 0 in (a["check_dx_score"], a["check_note_count"], a["check_break_range"]):
                failed_checks += 1
            new += 1
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return {"imported": new, "duplicates": dup, "failedChecks": failed_checks, "rejected": up.rejected}


def latest_key(con: sqlite3.Connection, player_id: str) -> str | None:
    row = con.execute(
        "SELECT key FROM plays WHERE player_id=? ORDER BY played_at DESC, track DESC LIMIT 1", (player_id,)
    ).fetchone()
    return row[0] if row else None
