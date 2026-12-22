"""Player requests, prospective targets and audited administrative changes."""

import json
from datetime import date

from foodleague_bot.config import FitnessClass
from foodleague_bot.db.repositories import Repository, utc_iso

from .game import remove_xp, rewrite_food
from .league import notify
from .settlement import DAY, close


def request_pause(service, tg, start, finish, now):
    if not now.astimezone(service.community_timezone).date() <= start <= finish:
        raise ValueError("Use /pause YYYY-MM-DD YYYY-MM-DD starting today or later.")
    with service.database.transaction() as db:
        user, _, _ = service._active_context(Repository(db), tg, now)
        db.execute(
            "INSERT INTO pauses(user_id,start,finish) VALUES(?,?,?)",
            (user["id"], str(start), str(finish)),
        )
    return "Pause requested. Keep logging until approval."


def new_target(db, e, d, kcal, protein, weight, source):
    args = (e["user_id"], e["season_id"])
    if not 0 < kcal <= 100000 or not 0 < protein <= 1000:
        raise ValueError("Check calories and protein.")
    db.execute(
        "INSERT INTO targets VALUES(?,?,?,?,?,?,?)", (*args, str(d), kcal, protein, weight, source)
    )


def recalibrate(service, tg, now):
    d = now.astimezone(service.community_timezone).date()
    with service.database.transaction() as db:
        user, _, e = service._active_context(Repository(db), tg, now)
        u = user["id"]
        if db.execute(
            "SELECT 1 FROM targets WHERE user_id=? AND season_id=? AND substr(effective,1,7)=?",
            (u, e["season_id"], str(d)[:7]),
        ).fetchone():
            raise ValueError("Already set for this month.")
        row = db.execute(
            "SELECT avg(weight_kg),count(*) FROM weight_logs WHERE user_id=? AND local_date BETWEEN ? AND ?",
            (u, str(d - 13 * DAY), str(d)),
        ).fetchone()
        if row[1] < 3:
            raise ValueError("Keep current target. Need three weigh-ins in 14 days.")
        p = db.execute("SELECT * FROM player_profiles WHERE user_id=?", (u,)).fetchone()
        calc = service.builds.calculate(
            FitnessClass(e["class_name"]),
            e["calorie_modifier"],
            p["age"],
            p["sex"],
            p["height_cm"],
            row[0],
            p["activity_level"],
        )
        new_target(db, e, d, calc.calorie_target, e["protein_target"], row[0], "monthly")
        db.execute(
            "UPDATE season_enrollments SET calorie_target=?,maintenance_calories=?,bmr=? WHERE id=?",
            (calc.calorie_target, calc.maintenance_calories, calc.bmr, e["id"]),
        )
        return f"From {d} · {calc.calorie_target} kcal · {e['protein_target']}g protein unchanged"


def replay(repo, e, start, now, cfg):
    """Recompute the affected suffix only. The caller holds a write transaction."""
    db = repo.connection
    u, s = e["user_id"], e["season_id"]
    args = (u, s, str(start))
    dates = [
        date.fromisoformat(r[0])
        for r in db.execute(
            "SELECT local_date FROM daily_matches WHERE user_id=? AND season_id=? AND local_date>=? ORDER BY local_date",
            args,
        )
    ]
    if not dates:
        raise ValueError("Choose a settled meal from the active season.")
    for d in dates:
        remove_xp(db, (u, s, str(d)), "DAILY_GRADE_%")
    for table in ("lp_transactions", "rank_history", "progress", "daily_matches"):
        db.execute(f"DELETE FROM {table} WHERE user_id=? AND season_id=? AND local_date>=?", args)
    e["season_lp"] = repo.recompute_season_lp(u, s, 0)
    previous = repo.latest_match_before(u, s, start)
    e["current_streak"] = previous["streak_count"] if previous else 0
    db.execute(
        "UPDATE player_profiles SET best_streak=(SELECT coalesce(max(lifetime_streak),0) FROM progress WHERE user_id=?) WHERE user_id=?",
        (u, u),
    )
    db.execute(
        """DELETE FROM user_achievements WHERE user_id=? AND season_id=? AND achievement_id IN
    (SELECT id FROM achievements WHERE code!='First Blood')""",
        (u, s),
    )
    for d in dates:
        close(repo, e, d, cfg, now, send=False)
    from .league import award

    for threshold, name in [
        (7, "Locked In"),
        (14, "Unstoppable"),
        (30, "Deathless"),
        (60, "Legendary"),
    ]:
        if db.execute(
            "SELECT 1 FROM progress WHERE user_id=? AND lifetime_streak>=?", (u, threshold)
        ).fetchone():
            award(db, u, s, name, utc_iso(now))
    if db.execute(
        'SELECT 1 FROM rank_history WHERE user_id=? AND rank_name="Challenger"', (u,)
    ).fetchone():
        award(db, u, s, "Challenger", utc_iso(now))
    total = (
        db.execute("SELECT sum(complete_day) FROM daily_matches WHERE user_id=?", (u,)).fetchone()[
            0
        ]
        or 0
    )
    for threshold, name in [(1, "Summoner"), (100, "Centurion")]:
        if total >= threshold:
            award(db, u, s, name, utc_iso(now))


def manage(service, admins, tg, cmd, args, now):
    if tg not in admins:
        raise PermissionError("Admin access required.")
    today = now.astimezone(service.community_timezone).date()
    with service.database.transaction() as db:
        repo = Repository(db)
        admin = service._get_user_by_telegram_id(repo, tg)
        season = service.season(repo, now)
        s = season["id"]
        if cmd == "admin":
            pending = [
                f"#{r[0]} · {r[1]} · {r[2]} to {r[3]}"
                for r in db.execute(
                    "SELECT p.id,u.display_name,p.start,p.finish FROM pauses p JOIN users u ON p.user_id=u.id WHERE status='pending'"
                )
            ]
            players = [
                f"{r[0]} · {r[1]}"
                for r in db.execute("SELECT telegram_user_id,display_name FROM users")
            ]
            return "\n".join(
                [
                    "Pause requests",
                    *pending,
                    "/approve or /deny requestID reason",
                    "/target telegramID kcal protein reason (tomorrow)",
                    "/correct telegramID mealID kcal protein carbs fat reason",
                    "/audit",
                    "Players",
                    *players,
                ]
            )
        if cmd == "audit":
            return (
                "\n".join(
                    " · ".join(map(str, r))
                    for r in db.execute(
                        "SELECT created_at_utc,admin_user_id,target_user_id,action,reason FROM admin_audit_logs ORDER BY id DESC LIMIT 20"
                    )
                )
                or "No actions."
            )
        ref = int(args[0])
        if cmd in ("approve", "deny"):
            row = db.execute(
                "SELECT * FROM pauses WHERE id=? AND status='pending'", (ref,)
            ).fetchone()
            if not row:
                raise ValueError("Unknown or reviewed request.")
            before = dict(row)
            u = row["user_id"]
            start = max(str(today), row["start"])
            status = "approved" if cmd == "approve" else "denied"
            if cmd == "approve" and start > row["finish"]:
                raise ValueError("Expired request. Use /deny.")
            if (
                cmd == "approve"
                and db.execute(
                    "SELECT 1 FROM xp_transactions WHERE user_id=? AND local_date=?", (u, start)
                ).fetchone()
            ):
                raise ValueError("Activity already logged. Request a pause starting tomorrow.")
            db.execute("UPDATE pauses SET status=?,start=? WHERE id=?", (status, start, ref))
            after = {"status": status, "start": start, "finish": row["finish"]}
            message = f"Pause {status} · {start} to {row['finish']}"
            reason = " ".join(args[1:])
        else:
            user = db.execute("SELECT id FROM users WHERE telegram_user_id=?", (ref,)).fetchone()
            if not user or not (e := repo.get_enrollment(user[0], s)):
                raise ValueError("Unknown player.")
            u = user[0]
            if cmd == "target":
                kcal, protein = map(int, args[1:3])
                before = {"calories": e["calorie_target"], "protein": e["protein_target"]}
                after = {"calories": kcal, "protein": protein, "effective": str(today + DAY)}
                if db.execute(
                    "SELECT 1 FROM targets WHERE user_id=? AND season_id=? AND effective=?",
                    (u, s, str(today + DAY)),
                ).fetchone():
                    raise ValueError("Already scheduled.")
                new_target(db, e, today + DAY, kcal, protein, None, "admin")
                message = f"Targets from {today + DAY} · {kcal} kcal · {protein}g"
                reason = " ".join(args[3:])
            elif cmd == "correct":
                row = db.execute(
                    "SELECT * FROM food_logs WHERE user_id=? AND season_id=? AND id=? AND deleted=0",
                    (u, s, int(args[1])),
                ).fetchone()
                if not row:
                    raise ValueError("Unknown meal.")
                before = {k: row[k] for k in ("id", "calories", "protein_g", "carbs_g", "fat_g")}
                values = (int(args[2]), *map(float, args[3:6]))
                after = dict(zip(before, (row["id"], *values)))
                rewrite_food(db, row, values, now)
                replay(repo, e, date.fromisoformat(row["local_date"]), now, season["config"])
                message = f"Meal #{row['id']} corrected. Updated balance {e['season_lp']} LP."
                reason = " ".join(args[6:])
            else:
                raise ValueError("Unknown admin action.")
        if not reason.strip():
            raise ValueError("Include a reason for the audit log.")
        db.execute(
            "INSERT INTO admin_audit_logs VALUES(NULL,?,?,?,?,?,?,?,?)",
            (admin["id"], u, s, cmd, reason, json.dumps(before), json.dumps(after), utc_iso(now)),
        )
        notify(db, u, message)
        return message
