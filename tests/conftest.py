from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from foodleague_bot.config import FitnessClass
from foodleague_bot.db.database import Database
from foodleague_bot.services.game import FoodLeagueService


@pytest.fixture
def service(tmp_path: Path) -> FoodLeagueService:
    database = Database(tmp_path / "foodleague.sqlite3")
    database.initialize()
    return FoodLeagueService(database)


@pytest.fixture
def base_now() -> datetime:
    return datetime(2026, 8, 1, 4, 0, tzinfo=UTC)


def onboard(
    service: FoodLeagueService,
    telegram_user_id: int = 1001,
    now: datetime | None = None,
) -> None:
    now = now or datetime(2026, 8, 1, 4, 0, tzinfo=UTC)
    service.register_user(telegram_user_id, "player", "Player One", now=now)
    service.enroll_build(
        telegram_user_id=telegram_user_id,
        fitness_class=FitnessClass.FIGHTER,
        calorie_modifier_percent=0,
        age=30,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="moderate",
        now=now,
    )


def log_s_grade_day(
    service: FoodLeagueService,
    telegram_user_id: int,
    day_index: int,
    base_now: datetime,
) -> None:
    at = base_now + timedelta(days=day_index)
    summary = service.today(telegram_user_id, at_utc=at)
    service.log_food(
        telegram_user_id=telegram_user_id,
        calories=summary.calorie_target,
        protein_g=summary.protein_target,
        carbs_g=220,
        fat_g=70,
        telegram_message_id=10_000 + day_index,
        logged_at_utc=at,
    )
