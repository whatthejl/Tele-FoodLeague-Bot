import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from conftest import log_s_grade_day, onboard

from foodleague_bot.config import GameConfig
from foodleague_bot.services.game import FoodLeagueService
from foodleague_bot.services.league import board
from foodleague_bot.services.management import manage, recalibrate, request_pause
from foodleague_bot.services.nutrition import NutritionGradeService, NutritionTotals
from foodleague_bot.telegram.bot import Controller
from foodleague_bot.telegram.reports import report
from foodleague_bot.telegram.worker import Worker, backup

DAY = timedelta(days=1)
U = 1001


@pytest.mark.parametrize(
    "delta,points", [(0, 100), (5, 100), (10, 90), (15, 75), (20, 60), (30, 30), (50, 0), (60, 0)]
)
def test_scoring(delta, points):
    grade = NutritionGradeService(GameConfig()).grade_day
    for sign in (-1, 1):
        a = grade(NutritionTotals(1, 2000 + sign * 20 * delta, 110), 2000, 100)
        b = grade(NutritionTotals(3, 2000 + sign * 20 * delta, 100, 400, 100), 2000, 100)
        assert a == b
        assert a.calorie_score == points
        assert a.score == points * 0.6 + 40
    assert grade(NutritionTotals(1, 2000, 89), 2000, 100).grade == "A"
    assert grade(NutritionTotals(1, 2000, 90), 2000, 100).grade == "S"
    assert grade(NutritionTotals(1, 5, 0), 2000, 100).grade == "C"


def test_afk_floor_and_midnight(service, base_now):
    onboard(service)
    service.record_gym(U, 1, "photo", checked_in_at_utc=base_now)
    midnight = base_now + timedelta(hours=12)
    with pytest.raises(ValueError):
        service.finalize_day(U, base_now.date(), midnight - timedelta(seconds=1))
    service.settle(midnight)
    assert service.profile(U, midnight)["profile"]["lifetime_xp"] == 20
    assert service.profile(U, midnight)["rank"].total_lp == 0
    with pytest.raises(ValueError):
        service.log_food(U, 500, 10, logged_at_utc=base_now)
    log_s_grade_day(service, U, 2, base_now)
    for _ in range(2):
        service.settle(base_now + 3 * DAY)
        assert service.profile(U, base_now + 3 * DAY)["rank"].total_lp == 21
    with service.database.transaction() as db:
        assert [r[0] for r in db.execute("SELECT lp_amount FROM lp_transactions ORDER BY id")] == [
            0,
            0,
            21,
        ]


def test_shields_pause_and_return(service, base_now):
    onboard(service)
    for i in range(60):
        log_s_grade_day(service, U, i, base_now)
    now = base_now + 60 * DAY
    service.settle(now)
    assert service.today(U, now).shields == 2
    request_pause(service, U, now.date(), now.date(), now)
    with pytest.raises(PermissionError):
        manage(service, {7}, U, "approve", ["1", "test"], now)
    manage(service, {7}, 7, "approve", ["1", "travel"], now)
    service.settle(now + 4 * DAY)
    with service.database.transaction() as db:
        assert [
            tuple(r)
            for r in db.execute(
                "SELECT grade,streak_count,total_lp FROM daily_matches ORDER BY local_date DESC LIMIT 4"
            )
        ] == [("AFK", 0, -5), ("AFK", 60, -5), ("AFK", 60, 0), ("Paused", 60, 0)]
        assert db.execute("SELECT count(*) FROM admin_audit_logs").fetchone()[0] == 1


def test_build_and_season_rollover(service, base_now):
    onboard(service)
    end = base_now + 92 * DAY
    for i in range(92):
        log_s_grade_day(service, U, i, base_now)
    service.settle(end)
    service.settle(end)
    with service.database.transaction() as db:
        archived = json.loads(db.execute("SELECT results FROM archives").fetchone()[0])
        assert archived["table"][0]["completed"] == 92
        assert archived["honours"]["Champion"] == ["Player One"]
        assert db.execute("SELECT count(*) FROM seasons").fetchone()[0] == 2
        assert db.execute("SELECT seasons_completed FROM class_mastery").fetchone()[0] == 1
    onboard(service, now=end)
    assert service.today(U, end).season_lp == service.today(U, end).shields == 0
    log_s_grade_day(service, U, 92, base_now)
    service.settle(end + DAY)
    assert "streak 93" in report(service, U, "profile", [], end + DAY)
    assert service.today(U, end + DAY).streak == 1
    assert "Champion" in report(service, U, "honours", [], end + DAY)


def test_meals_and_admin_replay(service, base_now):
    onboard(service)
    service.log_food(U, 50, 2, telegram_message_id=8, logged_at_utc=base_now)
    service.change_food(U, 1, [500, 20, 0, 0], base_now)
    service.change_food(U, 1, None, base_now)
    assert service.today(U, base_now).xp_so_far == 0
    log_s_grade_day(service, U, 0, base_now)
    log_s_grade_day(service, U, 1, base_now)
    now = base_now + 2 * DAY
    service.settle(now)
    for _ in range(2):
        manage(service, {7}, 7, "correct", ["1001", "2", "300", "10", "20", "10", "typo"], now)
        assert service.profile(U, now)["profile"]["lifetime_xp"] == 130
        assert service.profile(U, now)["rank"].total_lp == 26
        assert "C" in report(service, U, "history", [], now)
    with service.database.transaction() as db:
        assert db.execute("SELECT count(*) FROM rank_history").fetchone()[0] == 2


def test_monthly(service, base_now):
    onboard(service)
    for i in range(28, 31):
        service.record_weight(U, 75 + i % 2, i, base_now + i * DAY)
    now = base_now + 31 * DAY
    service.settle(now)
    before = service.today(U, now)
    recalibrate(service, U, now)
    after = service.today(U, now)
    assert after.calorie_target < before.calorie_target
    assert before.protein_target == after.protein_target
    with pytest.raises(ValueError):
        recalibrate(service, U, now)
    manage(service, {7}, 7, "target", ["1001", "2000", "135", "approved"], now)
    assert service.today(U, now).protein_target == after.protein_target
    service.settle(now + DAY)
    assert service.today(U, now + DAY).protein_target == 135


def test_tie_week_and_frozen_rules(service, base_now):
    for u in [U, 2]:
        onboard(service, u)
        log_s_grade_day(service, u, 0, base_now)
    restarted = FoodLeagueService(service.database, GameConfig(xp_per_lp=20))
    restarted.settle(base_now + 2 * DAY)
    with service.database.transaction() as db:
        assert [(r["position"], r["lp"]) for r in board(db, 1)] == [(1, 21), (1, 21)]
    assert "+0 LP" in report(service, U, "weekly", [], base_now + 2 * DAY)
    assert "Player One" in report(service, U, "podiums", [], base_now + 2 * DAY)


def test_telegram(service, base_now, monkeypatch):
    controller = Controller(service, players={U})
    assert not controller.allowed(2)
    user = NS(id=U, username="p", full_name="Player")
    state = {}
    msg = NS(
        message_id=1,
        photo=[],
        video_note=None,
        chat=NS(type="private"),
        date=base_now,
        reply_text=AsyncMock(return_value=NS(message_id=99)),
    )
    monkeypatch.setattr("foodleague_bot.telegram.bot.utc_now", lambda: base_now)

    def send(text, callback=False):
        msg.message_id += 1
        msg.text = text
        query = NS(data=text, message=NS(message_id=99), answer=AsyncMock()) if callback else None
        asyncio.run(
            controller.handle(
                NS(effective_message=msg, callback_query=query, effective_user=user),
                NS(user_data=state),
            )
        )
        return msg.reply_text.call_args.args[0]

    for text in ["/start", "/build", "Tank", "0", "30", "male", "180", "80", "moderate", "150"]:
        send(text)
    assert "Build locked" in send("lock", True)
    assert "Projected" in send("/food 1500 120")
    assert "Gym" in send("/gym").title()
    msg.photo = [NS(file_id="photo")]
    msg.caption = ""
    assert "Gym logged" in send("")
    msg.caption = "steps 2026-08-01 15500"
    assert "+25 XP" in send("")
    msg.caption = "steps 2026-07-31 15500"
    assert "dated screenshot" in send("")
    msg.photo = []
    for cmd in (
        "/weight 80",
        "/season",
        "/profile",
        "/today",
        "/trends",
        "/history",
        "/meals",
        "/achievements",
        "/leaderboard",
        "/weekly",
        "/composition 20 33",
    ):
        assert "Unable" not in send(cmd)
    assert service.today(U, base_now).xp_so_far == 60
    service.settle(base_now + DAY)
    bot = NS(send_message=AsyncMock())
    for _ in range(2):
        asyncio.run(Worker(controller).deliver(bot))
    assert bot.send_message.await_count == 1
    backup(service.database, base_now.date())
    assert list((service.database.path.parent / "backups").glob("*.sqlite3"))


def test_preselection_catchup(service, base_now):
    from foodleague_bot.config import FitnessClass

    onboard(service)
    service.enroll_build(
        U, FitnessClass.TANK, 12, 31, "male", 175, 80, "light", now=base_now, next_season=True
    )
    assert service.profile(U, base_now)["enrollment"]["class_name"] == "Fighter"
    service.settle(base_now + 94 * DAY)
    assert service.profile(U, base_now + 94 * DAY)["enrollment"]["class_name"] == "Tank"
    with service.database.transaction() as db:
        assert db.execute("SELECT count(*) FROM daily_matches WHERE season_id=2").fetchone()[0] == 2


def test_migration(service, base_now):
    onboard(service)
    log_s_grade_day(service, U, 0, base_now)
    service.settle(base_now + DAY)
    with service.database.transaction() as db:
        db.executescript("DROP TABLE targets; DROP TABLE progress; PRAGMA user_version=0;")
    service.database.initialize()
    service.database.initialize()
    assert service.database.path.with_suffix(".pre-v11.sqlite3").exists()
    assert service.today(U, base_now + DAY).season_lp == 21
    with service.database.transaction() as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT completed FROM progress").fetchone()[0] == 1


def test_photos_and_video(service, base_now, monkeypatch):
    onboard(service)
    user = NS(id=U, username="p", full_name="Player")
    file = NS(download_as_bytearray=AsyncMock(return_value=b""))
    msg = NS(
        message_id=4,
        photo=[NS(file_id="food")],
        video_note=None,
        caption="800 40 90 10",
        get_bot=lambda: NS(get_file=AsyncMock(return_value=file)),
    )
    state = {}
    controller = Controller(service)

    def action(text):
        return asyncio.run(controller.dispatch(user, msg, text, state, base_now))

    action("")
    assert service.today(U, base_now).calories == 0
    msg.photo = []
    action("500 35 45 20")
    action("save")
    assert service.today(U, base_now).calories == 500
    msg.video_note = NS(file_id="gym")
    action("")
    action("")
    assert service.today(U, base_now).xp_so_far == 25


def test_season_accolades_and_maximum(service, base_now):
    onboard(service)
    for i in range(92):
        t = base_now + i * DAY
        log_s_grade_day(service, U, i, base_now)
        service.record_gym(U, i, "gym", checked_in_at_utc=t)
        service.record_steps(U, 15000, i, "screen", t.date(), checked_in_at_utc=t)
        service.record_weight(U, 80, i, t)
    end = base_now + 92 * DAY
    service.settle(end)
    assert "Challenger" in report(service, U, "honours", [], end)
    with service.database.transaction() as db:
        assert tuple(
            db.execute(
                "SELECT daily_xp,total_lp FROM daily_matches ORDER BY local_date DESC LIMIT 1"
            ).fetchone()
        ) == (160, 37)
    onboard(service, now=end)
    for i in range(8):
        log_s_grade_day(service, U, 92 + i, base_now)
    third = end + 92 * DAY
    service.settle(third)
    onboard(service, now=third)
    service.settle(third + 90 * DAY)
    assert report(service, U, "achievements", [], third + 90 * DAY).count("🏅") == 11
