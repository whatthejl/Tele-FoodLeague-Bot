"""Standings are computed from actual LP deltas, including the zero floor."""

import json
from datetime import timedelta

from .ranks import RankService
from .seasons import day

BADGES = {
    "First Blood": "Log food",
    "Summoner": "Complete a match",
    "Locked In": "7-day streak",
    "Unstoppable": "14-day streak",
    "Deathless": "30-day streak",
    "Legendary": "60-day streak",
    "Centurion": "100 completed matches",
    "Veteran": "Finish a season",
    "Season Champion": "Finish first",
    "Challenger": "Reach Challenger",
    "Class Specialist": "Finish three seasons with one class",
}


def award(db, u, s, name, now):
    db.execute(
        "INSERT OR IGNORE INTO achievements(code,name,description,created_at_utc) VALUES(?,?,?,?)",
        (name, name, BADGES[name], now),
    )
    db.execute(
        """INSERT OR IGNORE INTO user_achievements(user_id,achievement_id,season_id,earned_at_utc)
    SELECT ?,id,?,? FROM achievements WHERE code=?""",
        (u, s, now, name),
    )


def board(db, s, start="", stop="9999-12-31"):
    rows = db.execute(
        """SELECT e.user_id, e.class_name,COALESCE(u.display_name,'Player '||u.id) AS name,
    COALESCE(sum(m.total_lp),0) lp, COALESCE(sum(m.complete_day),0) completed,
    COALESCE(sum(m.grade IN ('S','A')),0) strong, COALESCE(sum(m.grade='S'),0) excellent,
    COALESCE(max(m.streak_count),0) longest,
    COALESCE((SELECT max(total_lp) FROM rank_history h WHERE h.user_id=e.user_id AND h.season_id=e.season_id),0) peak
    FROM season_enrollments e JOIN users u ON u.id=e.user_id
    LEFT JOIN daily_matches m ON m.user_id=e.user_id AND m.season_id=e.season_id
    AND m.local_date>=? AND m.local_date<?
    WHERE e.season_id=? AND date(e.created_at_utc,'+8 hours')<?
    GROUP BY e.user_id ORDER BY lp DESC,completed DESC,strong DESC,excellent DESC,e.user_id""",
        (str(start), str(stop), s, str(stop)),
    )
    result = []
    previous = None
    for index, row in enumerate(rows, 1):
        key = tuple(row[k] for k in ("lp", "completed", "strong", "excellent"))
        if previous != key:
            position = index
        previous = key
        result.append(dict(row, position=position))
    return result


def podiums(db, s, start, stop):
    weeks = {}
    monday = start - timedelta(days=start.weekday())
    while monday < stop:
        end = monday + timedelta(days=7)
        weeks[str(monday)] = [r for r in board(db, s, monday, min(end, stop)) if r["position"] <= 3]
        monday = end
    return weeks


def archive(db, season, zone, now):
    s = season["id"]
    start, end = [day(season[k], zone) for k in ("starts_at_utc", "ends_at_utc")]
    rows = board(db, s)
    ranks = RankService(season["config"])
    last_month = (
        (end.replace(day=1) - timedelta(days=1)).replace(day=1)
        if end.day == 1
        else end.replace(day=1)
    )
    clutch = {r["user_id"]: r["lp"] for r in board(db, s, last_month, end)}
    prior = db.execute(
        """SELECT results FROM archives JOIN seasons ON seasons.id=archives.season_id
    WHERE ends_at_utc=?""",
        (season["starts_at_utc"],),
    ).fetchone()
    past = {r["user_id"]: r for r in json.loads(prior[0])["table"]} if prior else {}
    for r in rows:
        u = r["user_id"]
        r.update(
            final_rank=ranks.rank_for_lp(r["lp"]).display,
            peak_rank=ranks.rank_for_lp(r["peak"]).display,
            clutch=clutch.get(u, 0),
        )
        if u in past:
            r["change"] = r["lp"] - past[u]["lp"]
        award(db, u, s, "Veteran", now)
        if r["position"] == 1:
            award(db, u, s, "Season Champion", now)
        db.execute(
            """INSERT INTO class_mastery(user_id,class_name,seasons_completed,completed_days,s_grades,updated_at_utc)
        VALUES(?,?,1,?,?,?) ON CONFLICT(user_id,class_name) DO UPDATE SET
        seasons_completed=seasons_completed+1, completed_days=completed_days+excluded.completed_days,
        s_grades=s_grades+excluded.s_grades,updated_at_utc=excluded.updated_at_utc""",
            (u, r["class_name"], r["completed"], r["excellent"], now),
        )
        if (
            db.execute(
                "SELECT seasons_completed FROM class_mastery WHERE user_id=? AND class_name=?",
                (u, r["class_name"]),
            ).fetchone()[0]
            >= 3
        ):
            award(db, u, s, "Class Specialist", now)
        notify(
            db,
            u,
            f"{season['name']} finished · #{r['position']} · {r['final_rank']}\nNew season! Choose /build to rejoin. See /honours.",
        )
    honours = {"Champion": [r["name"] for r in rows if r["position"] == 1]}
    for title, key in [
        ("Most Consistent", "completed"),
        ("MVP", "excellent"),
        ("Deathless", "longest"),
        ("Clutch Player", "clutch"),
        ("Most Improved", "change"),
    ]:
        values = [r[key] for r in rows if key in r]
        if values:
            honours[title] = [r["name"] for r in rows if r.get(key) == max(values)]
    results = {"table": rows, "honours": honours, "weeks": podiums(db, s, start, end)}
    db.execute("INSERT INTO archives VALUES(?,?)", (s, json.dumps(results)))
    db.execute("UPDATE seasons SET active=0 WHERE id=?", (s,))


def notify(db, u, body):
    db.execute(
        "INSERT INTO notices(recipient,body) SELECT telegram_user_id,? FROM users WHERE id=?",
        (body, u),
    )
