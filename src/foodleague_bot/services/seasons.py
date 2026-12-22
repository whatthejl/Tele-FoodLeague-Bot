"""Local, half-open seasons and immutable gameplay settings."""

import calendar
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, time

from foodleague_bot.config import GradeConfig


def day(timestamp, zone):
    return datetime.fromisoformat(timestamp).astimezone(zone).date()


def quarter(start):
    year, month = divmod(start.month + 2, 12)
    year += start.year
    month += 1
    return start.replace(
        year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1])
    )


def rules(db, season, cfg, zone):
    row = db.execute(
        "SELECT version,settings FROM rules WHERE season_id=?", (season["id"],)
    ).fetchone()
    if row:
        if row[0] != "1.1":
            raise ValueError("Unknown season rules")
        data = json.loads(row[1])
        data["grade"] = GradeConfig(**data["grade"])
        return replace(cfg, **data)
    days = (day(season["ends_at_utc"], zone) - day(season["starts_at_utc"], zone)).days
    thresholds = {}
    floor = 2800
    for name, lp in cfg.apex_rank_thresholds.items():
        thresholds[name] = max(floor, round(lp * days / 90))
        floor = thresholds[name] + 1
    cfg = replace(cfg, apex_rank_thresholds=thresholds)
    data = asdict(cfg)
    del data["classes"]
    db.execute("INSERT INTO rules VALUES (?,'1.1',?)", (season["id"], json.dumps(data)))
    return cfg


def current(repo, now, zone, cfg):
    season = repo.get_active_season(now)
    if not season:
        last = repo.connection.execute(
            "SELECT ends_at_utc FROM seasons WHERE ends_at_utc<=? ORDER BY ends_at_utc DESC LIMIT 1",
            (now.astimezone(UTC).isoformat(),),
        ).fetchone()
        start = day(last[0], zone) if last else now.astimezone(zone).date()
        while True:
            end = quarter(start)
            number = repo.connection.execute(
                "SELECT COALESCE(max(id),0)+1 FROM seasons"
            ).fetchone()[0]
            season = repo.create_season(
                f"Season {number}",
                datetime.combine(start, time.min, zone),
                datetime.combine(end, time.min, zone),
                True,
                now,
            )
            if end > now.astimezone(zone).date():
                break
            start = end
    season["config"] = rules(repo.connection, season, cfg, zone)
    return season
