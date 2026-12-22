from __future__ import annotations

from datetime import date, timedelta

import pytest
from conftest import log_s_grade_day, onboard

from foodleague_bot.config import DailyGrade, FitnessClass, GameConfig
from foodleague_bot.db.repositories import Repository
from foodleague_bot.services.ranks import RankService


def test_configured_grade_xp_values() -> None:
    config = GameConfig()
    assert config.grade_xp[DailyGrade.S] == 100
    assert config.grade_xp[DailyGrade.A] == 75
    assert config.grade_xp[DailyGrade.B] == 45
    assert config.grade_xp[DailyGrade.C] == 20
    assert config.grade_xp[DailyGrade.AFK] == 0


def test_first_food_xp_is_once_per_day(service, base_now) -> None:
    onboard(service, now=base_now)
    service.log_food(
        1001, calories=500, protein_g=30, telegram_message_id=1, logged_at_utc=base_now
    )
    service.log_food(
        1001, calories=400, protein_g=20, telegram_message_id=2, logged_at_utc=base_now
    )

    with service.database.transaction() as connection:
        repo = Repository(connection)
        user = repo.connection.execute(
            "SELECT * FROM users WHERE telegram_user_id = 1001"
        ).fetchone()
        season = repo.get_active_season(base_now)
        assert season is not None
        assert (
            repo.xp_total_for_day_event(
                user["id"], season["id"], date(2026, 8, 1), "FIRST_FOOD_LOG"
            )
            == 5
        )


def test_gym_and_weight_are_once_per_day(service, base_now) -> None:
    onboard(service, now=base_now)
    service.record_gym(1001, telegram_message_id=11, checked_in_at_utc=base_now)
    service.record_gym(1001, telegram_message_id=12, checked_in_at_utc=base_now)
    service.record_weight(1001, 80.1, telegram_message_id=21, logged_at_utc=base_now)
    service.record_weight(1001, 79.9, telegram_message_id=22, logged_at_utc=base_now)

    with service.database.transaction() as connection:
        repo = Repository(connection)
        user = repo.connection.execute(
            "SELECT * FROM users WHERE telegram_user_id = 1001"
        ).fetchone()
        season = repo.get_active_season(base_now)
        assert season is not None
        assert (
            repo.xp_total_for_day_event(user["id"], season["id"], date(2026, 8, 1), "GYM_CHECKIN")
            == 20
        )
        assert (
            repo.xp_total_for_day_event(
                user["id"], season["id"], date(2026, 8, 1), "WEIGHT_CHECKIN"
            )
            == 10
        )


def test_step_tier_upgrades_award_only_difference(service, base_now) -> None:
    onboard(service, now=base_now)
    first = service.record_steps(1001, 10_200, telegram_message_id=31, checked_in_at_utc=base_now)
    second = service.record_steps(1001, 12_800, telegram_message_id=32, checked_in_at_utc=base_now)
    third = service.record_steps(1001, 12_900, telegram_message_id=33, checked_in_at_utc=base_now)

    assert first["incremental_xp"] == 15
    assert second["incremental_xp"] == 5
    assert third["incremental_xp"] == 0


def test_finalize_converts_xp_to_lp_and_is_idempotent(service, base_now) -> None:
    onboard(service, now=base_now)
    log_s_grade_day(service, 1001, 0, base_now)

    first = service.finalize_day(1001, date(2026, 8, 1), now=base_now + timedelta(days=1))
    second = service.finalize_day(1001, date(2026, 8, 1), now=base_now + timedelta(days=1))

    assert first.grade == DailyGrade.S
    assert first.daily_xp == 105
    assert first.base_lp == 21
    assert first.total_lp == 21
    assert second.daily_xp == 105
    assert second.total_lp == 21
    assert second.rank.total_lp == 21


def test_streak_bonuses_activate_and_cap(service, base_now) -> None:
    onboard(service, now=base_now)
    final = None
    for index in range(35):
        log_s_grade_day(service, 1001, index, base_now)
        final = service.finalize_day(
            1001,
            date(2026, 8, 1) + timedelta(days=index),
            now=base_now + timedelta(days=index + 1),
        )

    assert final is not None
    assert final.streak_count == 35
    assert final.streak_bonus_lp == 5


def test_afk_day_one_has_no_penalty_day_two_has_penalty_and_resets_streak(
    service, base_now
) -> None:
    onboard(service, now=base_now)
    first = service.finalize_day(1001, date(2026, 8, 1), now=base_now + timedelta(days=1))
    second = service.finalize_day(1001, date(2026, 8, 2), now=base_now + timedelta(days=2))

    assert first.grade == DailyGrade.AFK
    assert first.afk_penalty_lp == 0
    assert first.streak_count == 0
    assert second.grade == DailyGrade.AFK
    assert second.afk_penalty_lp == -5
    assert second.streak_count == 0


def test_build_is_locked_after_active_season_starts(service, base_now) -> None:
    onboard(service, now=base_now)

    with pytest.raises(PermissionError):
        service.enroll_build(
            telegram_user_id=1001,
            fitness_class=FitnessClass.TANK,
            calorie_modifier_percent=10,
            age=30,
            sex="male",
            height_cm=180,
            weight_kg=80,
            activity_level="moderate",
            now=base_now,
        )

    result = service.enroll_build(
        telegram_user_id=1001,
        fitness_class=FitnessClass.TANK,
        calorie_modifier_percent=10,
        age=30,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="moderate",
        now=base_now,
        admin_override=True,
    )
    assert result["enrollment"]["class_name"] == "Tank"


def test_lifetime_xp_persists_while_new_season_lp_starts_at_zero(service, base_now) -> None:
    onboard(service, now=base_now)
    log_s_grade_day(service, 1001, 0, base_now)
    service.finalize_day(1001, date(2026, 8, 1), now=base_now + timedelta(days=1))
    first_profile = service.profile(1001, now=base_now)
    assert first_profile["profile"]["lifetime_xp"] == 105
    assert first_profile["enrollment"]["season_lp"] == 21

    with service.database.transaction() as connection:
        repo = Repository(connection)
        repo.create_season(
            "Season 2",
            starts_at_utc=base_now + timedelta(days=100),
            ends_at_utc=base_now + timedelta(days=200),
            active=True,
            now=base_now,
        )

    service.enroll_build(
        telegram_user_id=1001,
        fitness_class=FitnessClass.FIGHTER,
        calorie_modifier_percent=0,
        age=30,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="moderate",
        now=base_now + timedelta(days=120),
    )
    second_profile = service.profile(1001, now=base_now + timedelta(days=120))
    assert second_profile["profile"]["lifetime_xp"] == 105
    assert second_profile["enrollment"]["season_lp"] == 0


def test_rank_progression_rolls_divisions() -> None:
    ranks = RankService(GameConfig())
    assert ranks.rank_for_lp(0).display == "Iron IV 0 LP"
    assert ranks.rank_for_lp(109).display == "Iron III 9 LP"
    assert ranks.rank_for_lp(1_992).display == "Platinum I 92 LP"
    assert ranks.rank_for_lp(2_017).display == "Emerald IV 17 LP"
