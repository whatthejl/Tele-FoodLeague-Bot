import json
from datetime import date, datetime, timedelta

from foodleague_bot.config import DailyGrade, FitnessClass
from foodleague_bot.db.repositories import BuildInput, Repository, utc_iso

from .league import archive, award, notify
from .nutrition import GradeResult, NutritionGradeService, NutritionTotals
from .ranks import RankService
from .seasons import day, rules

DAY = timedelta(days=1)


def previous(db, u, s, d):
    row = db.execute(
        """SELECT * FROM progress WHERE user_id=? AND season_id=? AND local_date<?
    ORDER BY local_date DESC LIMIT 1""",
        (u, s, str(d)),
    ).fetchone()
    return dict(row) if row else {"afk": 0, "completed": 0, "shields": 0}


def paused(db, u, d):
    return bool(
        db.execute(
            "SELECT 1 FROM pauses WHERE user_id=? AND status='approved' AND ? BETWEEN start AND finish",
            (u, str(d)),
        ).fetchone()
    )


def project(repo, e, d, cfg):
    db = repo.connection
    u, s = e["user_id"], e["season_id"]
    totals = NutritionTotals(**repo.food_totals(u, s, d))
    target = db.execute(
        """SELECT calories,protein FROM targets WHERE user_id=? AND season_id=? AND effective<=?
    ORDER BY effective DESC LIMIT 1""",
        (u, s, str(d)),
    ).fetchone() or (e["calorie_target"], e["protein_target"])
    grade = NutritionGradeService(cfg).grade_day(totals, *target)
    if paused(db, u, d):
        grade = GradeResult(DailyGrade.PAUSED, 0, False, 0, 0)
    state = previous(db, u, s, d)
    count, shields, afk = state["completed"], state["shields"], state["afk"]
    streak = e["current_streak"]
    last = db.execute(
        "SELECT lifetime_streak FROM progress WHERE user_id=? AND local_date=?", (u, str(d - DAY))
    ).fetchone()
    life = last[0] if last else 0
    xp = repo.xp_total_for_day(u, s, d) + cfg.grade_xp[grade.grade]
    spent = base = bonus = penalty = 0
    if grade.complete_day:
        count += 1
        streak += 1
        life += 1
        afk = 0
        if count % 30 == 0:
            shields = min(2, shields + 1)
        base = xp // cfg.xp_per_lp
        bonus = max(
            (value for threshold, value in cfg.streak_lp_tiers if streak >= threshold), default=0
        )
    elif grade.grade == DailyGrade.AFK:
        afk += 1
        if shields:
            spent = 1
            shields -= 1
        else:
            streak = life = 0
        if afk >= 2:
            penalty = cfg.afk_penalty_lp
    delta = max(-e["season_lp"], base + bonus + penalty)
    return (
        {
            "grade": grade.grade,
            "complete_day": grade.complete_day,
            "calories": totals.calories,
            "protein_g": totals.protein_g,
            "adherence_score": grade.score,
            "daily_xp": xp,
            "base_lp": base,
            "streak_bonus_lp": bonus,
            "afk_penalty_lp": penalty,
            "total_lp": delta,
            "streak_count": streak,
        },
        (shields, spent, afk, count, life),
        target,
    )


def close(repo, e, d, cfg, now, send=True):
    db = repo.connection
    u, s = e["user_id"], e["season_id"]
    timestamp = utc_iso(now)
    match, state, _ = project(repo, e, d, cfg)
    grade = match["grade"]
    key = f"{u}:{s}:{d}"
    if match["complete_day"]:
        tx = repo.insert_xp_transaction(
            u, s, d, "DAILY_GRADE_" + grade.value, cfg.grade_xp[grade], f"daily-grade:{key}", now
        )
        repo.add_lifetime_xp_once(tx["id"])
    repo.insert_lp_transaction(
        u,
        s,
        d,
        "DAILY_MATCH_FINALIZATION",
        match["total_lp"],
        f"daily-lp:{key}",
        now,
        metadata=match,
    )
    repo.upsert_daily_match(user_id=u, season_id=s, local_day=d, now=now, **match)
    ranks = RankService(cfg)
    old = ranks.rank_for_lp(e["season_lp"])
    e["season_lp"] += match["total_lp"]
    e["current_streak"] = match["streak_count"]
    rank = ranks.rank_for_lp(e["season_lp"])
    repo.set_enrollment_progress(u, s, e["season_lp"], e["current_streak"], now)
    db.execute("INSERT INTO progress VALUES(?,?,?,?,?,?,?,?)", (u, s, str(d), *state))
    db.execute(
        "UPDATE player_profiles SET best_streak=max(best_streak,?) WHERE user_id=?", (state[-1], u)
    )
    db.execute(
        "INSERT INTO rank_history VALUES(NULL,?,?,?,?,?,?,?)",
        (u, s, str(d), rank.rank_name, rank.division_lp, rank.total_lp, timestamp),
    )
    if match["complete_day"]:
        award(db, u, s, "Summoner", timestamp)
        for days, name in [
            (7, "Locked In"),
            (14, "Unstoppable"),
            (30, "Deathless"),
            (60, "Legendary"),
        ]:
            if state[-1] >= days:
                award(db, u, s, name, timestamp)
        if (
            db.execute(
                "SELECT sum(complete_day) FROM daily_matches WHERE user_id=?", (u,)
            ).fetchone()[0]
            >= 100
        ):
            award(db, u, s, "Centurion", timestamp)
    if rank.rank_name == "Challenger":
        award(db, u, s, "Challenger", timestamp)
    if send:
        change = ""
        if (d + DAY).day == 1:
            notify(
                db,
                u,
                "Monthly review · /trends and /recalibrate to update calories using recent weights.",
            )
        if rank.rank_name != old.rank_name:
            change = "Promoted · " if rank.total_lp > old.total_lp else "Demoted · "
        notify(
            db,
            u,
            f"{d} · {grade.value} · {match['daily_xp']} XP · {match['total_lp']:+} LP\n{change}{rank.display}\nStreak {e['current_streak']} · Shields {state[0]}"
            + (" (used one)" if state[1] else ""),
        )
    return match


def settle(service, now):
    zone = service.community_timezone
    today = now.astimezone(zone).date()
    with service.database.transaction() as db:
        repo = Repository(db)
        seasons = db.execute(
            "SELECT * FROM seasons WHERE active=1 AND starts_at_utc<=? ORDER BY starts_at_utc",
            (utc_iso(now),),
        ).fetchall()
        # Create missing seasons first, including those entirely inside an outage.
        if seasons and not repo.get_active_season(now):
            service.season(repo, now)
            seasons = db.execute(
                "SELECT * FROM seasons WHERE active=1 AND starts_at_utc<=? ORDER BY starts_at_utc",
                (utc_iso(now),),
            ).fetchall()
        for row in seasons:
            season = dict(row)
            s = season["id"]
            cfg = season["config"] = rules(db, season, service.game_config, zone)
            end = day(season["ends_at_utc"], zone)
            for entry in db.execute(
                "SELECT * FROM season_enrollments WHERE season_id=?", (s,)
            ).fetchall():
                e = dict(entry)
                u = e["user_id"]
                last = db.execute(
                    "SELECT max(local_date) FROM daily_matches WHERE user_id=? AND season_id=?",
                    (u, s),
                ).fetchone()[0]
                d = (
                    date.fromisoformat(last) + DAY
                    if last
                    else max(day(e["created_at_utc"], zone), day(season["starts_at_utc"], zone))
                )
                while d < min(today, end):
                    close(repo, e, d, cfg, now, send=d == today - DAY)
                    d += DAY
                target = db.execute(
                    "SELECT calories,protein FROM targets WHERE user_id=? AND season_id=? AND effective<=? ORDER BY effective DESC LIMIT 1",
                    (u, s, str(today)),
                ).fetchone()
                if target and tuple(target) != (e["calorie_target"], e["protein_target"]):
                    db.execute(
                        "UPDATE season_enrollments SET calorie_target=?,protein_target=? WHERE id=?",
                        (*target, e["id"]),
                    )
            if end <= today:
                archive(db, season, zone, utc_iso(now))
                following = repo.get_active_season(datetime.fromisoformat(season["ends_at_utc"]))
                if following:
                    for queued in db.execute(
                        "SELECT user_id,build FROM next_builds WHERE season_id=?", (s,)
                    ).fetchall():
                        uid, raw = queued
                        data = json.loads(raw)
                        data["fitness_class"] = FitnessClass(data["fitness_class"])
                        build = BuildInput(**data)
                        if not repo.get_enrollment(uid, following["id"]):
                            repo.save_build(
                                uid,
                                following,
                                build,
                                datetime.fromisoformat(following["starts_at_utc"]),
                                False,
                            )
                            db.execute(
                                "INSERT INTO targets VALUES(?,?,?,?,?,?,?)",
                                (
                                    uid,
                                    following["id"],
                                    str(end),
                                    build.calorie_target,
                                    build.protein_target,
                                    build.weight_kg,
                                    "build",
                                ),
                            )
                            notify(db, uid, "Your preselected build is active. See /profile.")
                    db.execute("DELETE FROM next_builds WHERE season_id=?", (s,))
        if seasons:
            service.season(repo, now)
