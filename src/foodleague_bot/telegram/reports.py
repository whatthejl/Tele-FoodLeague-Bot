import json
from collections import Counter
from datetime import timedelta

from foodleague_bot.db.repositories import Repository
from foodleague_bot.services.league import BADGES, board, podiums
from foodleague_bot.services.ranks import RankService
from foodleague_bot.services.seasons import day


def dashboard(t):
    labels = {
        "FIRST_FOOD_LOG": "Food",
        "WEIGHT_CHECKIN": "Weight",
        "STEPS_TIER": f"{t.steps:,} steps",
        "GYM_CHECKIN": "Gym",
    }
    events = " · ".join(f"{labels.get(k, k)} +{v}" for k, v in t.activities.items())
    return (
        f"Today · {t.rank.display}\n{t.calories}/{t.calorie_target} kcal · {t.protein_g:g}/{t.protein_target}g protein\n"
        f"{events or 'No activity XP yet'} · {t.xp_so_far} XP\n"
        f"Projected {t.projected_grade.value} · {t.projected_score:.1f}/100 · {t.pending_lp:+} LP pending\n"
        f"Streak {t.streak} · Shields {t.shields} · {t.steps:,} steps"
    )


def report(service, tg, cmd, args, now):
    zone = service.community_timezone
    d = now.astimezone(zone).date()
    if cmd == "today":
        return dashboard(service.today(tg, now))
    with service.database.transaction() as db:
        repo = Repository(db)
        user = service._get_user_by_telegram_id(repo, tg)
        season = service.season(repo, now)
        u, s = user["id"], season["id"]
        start, end = [day(season[k], zone) for k in ("starts_at_utc", "ends_at_utc")]
        rank = RankService(season["config"]).rank_for_lp
        if cmd == "season":
            return (
                f"{season['name']} · ID {s} · Day {(d - start).days + 1}/{(end - start).days}\n{start} through {end - timedelta(days=1)}\n"
                + " · ".join(f"{k} {v}" for k, v in season["config"].apex_rank_thresholds.items())
                + "\n/leaderboard · /weekly · /honours · /podiums"
            )
        if cmd in ("weekly", "leaderboard"):
            weekly = cmd == "weekly"
            since = d - timedelta(days=d.weekday()) if weekly else start
            rows = board(db, s, since)
            lines = [
                f"#{r['position']} {r['name']} · "
                + (f"{r['lp']:+} LP" if weekly else f"{r['lp']} LP · {rank(r['lp']).rank_name}")
                + f" · {r['completed']} matches"
                for r in rows
            ]
            return (
                "\n".join(
                    [("Weekly net LP" if weekly else season["name"]) + " · settled matches", *lines]
                )
                if lines
                else "No players yet."
            )
        if cmd in ("honours", "podiums"):
            if cmd == "podiums" and not args:
                weeks = podiums(db, s, start, d - timedelta(days=d.weekday()))
            else:
                row = db.execute(
                    "SELECT season_id,results FROM archives WHERE season_id=?"
                    if args
                    else "SELECT season_id,results FROM archives ORDER BY season_id DESC LIMIT 1",
                    (int(args[0]),) if args else (),
                ).fetchone()
                if not row:
                    return "No archived season yet."
                results = json.loads(row[1])
                if cmd == "honours":
                    return "\n".join(
                        [
                            f"Season {row[0]}",
                            *[f"{k} · {', '.join(v)}" for k, v in results["honours"].items()],
                            *[
                                f"#{r['position']} {r['name']} · {r['lp']} LP · peak {r['peak_rank']}"
                                for r in results["table"]
                            ],
                        ]
                    )
                weeks = results["weeks"]
            return (
                "\n".join(
                    f"{monday} · "
                    + " · ".join(f"#{r['position']} {r['name']} {r['lp']:+}" for r in rows)
                    for monday, rows in weeks.items()
                )
                or "No finished weeks yet."
            )
        if cmd == "achievements":
            unlocked = {
                r[0]
                for r in db.execute(
                    "SELECT code FROM achievements JOIN user_achievements ON achievements.id=achievement_id WHERE user_id=?",
                    (u,),
                )
            }
            return "\n".join(
                f"{'🏅' if k in unlocked else '○'} {k} · {v}" for k, v in BADGES.items()
            )
        if cmd == "history":
            page = max(0, int(args[0]) - 1) if args else 0
            lines = []
            for r in db.execute(
                """SELECT m.*,group_concat(f.id) meals FROM daily_matches m LEFT JOIN food_logs f
            USING(user_id,season_id,local_date) WHERE m.user_id=? GROUP BY m.id ORDER BY m.local_date DESC LIMIT 14 OFFSET ?""",
                (u, page * 14),
            ):
                lines.append(
                    f"{r['local_date']} · {r['grade']} · {r['daily_xp']} XP · {r['total_lp']:+} LP · meals {r['meals'] or '—'}"
                )
            return (
                "\n".join([*lines, f"/history {page + 2} for older matches"])
                if lines
                else "No more matches."
            )
        if cmd == "meals":
            rows = db.execute(
                "SELECT * FROM food_logs WHERE user_id=? AND season_id=? AND local_date=? AND deleted=0",
                (u, s, str(d)),
            )
            return "\n".join(
                [
                    *[
                        f"#{r['id']} · {r['calories']} kcal · P {r['protein_g']:g} C {r['carbs_g']:g} F {r['fat_g']:g}"
                        for r in rows
                    ],
                    "/edit ID kcal protein carbs fat · /delete ID",
                ]
            )
        e = repo.get_enrollment(u, s)
        if not e:
            raise LookupError("Choose /build to join this season.")
        if cmd == "trends":
            recent = db.execute(
                "SELECT local_date,weight_kg FROM weight_logs WHERE user_id=? AND season_id=? ORDER BY local_date DESC",
                (u, s),
            ).fetchall()
            if not recent:
                return "Record a /weight first."
            initial = db.execute(
                "SELECT weight FROM targets WHERE user_id=? AND season_id=? ORDER BY effective LIMIT 1",
                (u, s),
            ).fetchone()
            lines = [
                f"Latest {recent[0][1]:g} kg · {recent[0][1] - (initial[0] if initial and initial[0] else recent[-1][1]):+.2f} kg since start"
            ]
            for n in (7, 14):
                values = [r[1] for r in recent if r[0] >= str(d - timedelta(days=n - 1))]
                if values:
                    lines.append(
                        f"{n} days · mean {sum(values) / len(values):.2f} kg · change {values[0] - values[-1]:+.2f} kg ({len(values)} measurements)"
                    )
            return "\n".join(lines)
        if cmd == "composition":
            fat, muscle = map(float, args)
            if not 0 < fat < 100 or not 0 < muscle < 700:
                raise ValueError("Use /composition bodyFatPercent muscleKg")
            db.execute(
                "INSERT OR REPLACE INTO measurements VALUES(?,?,?,?)", (u, str(d), fat, muscle)
            )
            return "Measurements saved. Optional measurements do not change scores."
        p = db.execute("SELECT * FROM player_profiles WHERE user_id=?", (u,)).fetchone()
        state = db.execute(
            "SELECT * FROM progress WHERE user_id=? ORDER BY local_date DESC LIMIT 1", (u,)
        ).fetchone()
        counts = Counter(
            r[0]
            for r in db.execute(
                "SELECT grade FROM daily_matches WHERE user_id=? AND season_id=?", (u, s)
            )
        )
        peak = db.execute(
            "SELECT coalesce(max(total_lp),0) FROM rank_history WHERE user_id=? AND season_id=?",
            (u, s),
        ).fetchone()[0]
        past = []
        for row in db.execute("SELECT season_id,results FROM archives ORDER BY season_id DESC"):
            for r in json.loads(row[1])["table"]:
                if r["user_id"] == u:
                    past.append(
                        f"S{row[0]} · {r['class_name']} · #{r['position']} · {r['final_rank']} · peak {r['peak_rank']}"
                    )
        return "\n".join(
            [
                f"{user['display_name']} · {rank(e['season_lp']).display} ({e['season_lp']} total) · peak {rank(peak).display}",
                f"{e['class_name']} {e['calorie_modifier']:+.1%} · {e['calorie_target']} kcal · {e['protein_target']}g protein",
                " · ".join(f"{k} {counts[k]}" for k in ("S", "A", "B", "C", "AFK")),
                f"Season streak {e['current_streak']} · Shields {state['shields'] if state and state['season_id'] == s else 0}",
                f"Lifetime XP {p['lifetime_xp']} · streak {state['lifetime_streak'] if state else 0} · best {p['best_streak']}",
                *past,
            ]
        )
