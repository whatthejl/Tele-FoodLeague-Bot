from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from zoneinfo import ZoneInfo


class FitnessClass(StrEnum):
    ASSASSIN = "Assassin"
    FIGHTER = "Fighter"
    TANK = "Tank"

    @classmethod
    def parse(cls, value: str) -> FitnessClass:
        normalized = value.strip().lower()
        for item in cls:
            if item.value.lower() == normalized:
                return item
        raise ValueError(f"Unknown class '{value}'. Choose Assassin, Fighter, or Tank.")


class DailyGrade(StrEnum):
    S = "S"
    A = "A"
    B = "B"
    C = "C"
    AFK = "AFK"
    PAUSED = "Paused"


@dataclass(frozen=True)
class ClassConfig:
    default_modifier: float
    description: str


@dataclass(frozen=True)
class GradeConfig:
    calorie_weight: float = 0.60
    protein_weight: float = 0.40
    thresholds: dict[DailyGrade, float] = field(
        default_factory=lambda: {
            DailyGrade.S: 90,
            DailyGrade.A: 80,
            DailyGrade.B: 65,
            DailyGrade.C: 1,
        }
    )


@dataclass(frozen=True)
class GameConfig:
    grade_xp: dict[DailyGrade, int] = field(
        default_factory=lambda: {
            DailyGrade.S: 100,
            DailyGrade.A: 75,
            DailyGrade.B: 45,
            DailyGrade.C: 20,
            DailyGrade.AFK: 0,
            DailyGrade.PAUSED: 0,
        }
    )
    first_food_xp: int = 5
    gym_xp: int = 20
    weight_xp: int = 10
    xp_per_lp: int = 5
    afk_penalty_lp: int = -5
    min_season_lp: int = 0
    step_tiers: tuple[tuple[int, int], ...] = (
        (5000, 5),
        (7500, 10),
        (10000, 15),
        (12500, 20),
        (15000, 25),
    )
    streak_lp_tiers: tuple[tuple[int, int], ...] = (
        (7, 1),
        (14, 2),
        (21, 3),
        (28, 4),
        (35, 5),
    )
    classes: dict[FitnessClass, ClassConfig] = field(
        default_factory=lambda: {
            FitnessClass.ASSASSIN: ClassConfig(
                default_modifier=-0.15,
                description="Fat loss while maintaining muscle and performance.",
            ),
            FitnessClass.FIGHTER: ClassConfig(
                default_modifier=0.0,
                description="Maintenance, recomposition, or very slow lean gain.",
            ),
            FitnessClass.TANK: ClassConfig(
                default_modifier=0.15,
                description="Intentional muscle and weight gain.",
            ),
        }
    )
    grade: GradeConfig = field(default_factory=GradeConfig)
    numbered_division_lp: int = 100
    apex_rank_thresholds: dict[str, int] = field(
        default_factory=lambda: {
            "Master": 2800,
            "Grandmaster": 2900,
            "Challenger": 3000,
        }
    )


@dataclass(frozen=True)
class RuntimeSettings:
    telegram_bot_token: str | None
    gemini_api_key: str | None
    gemini_model: str
    database_url: str
    community_timezone: ZoneInfo
    admin_telegram_ids: frozenset[int]
    log_level: str

    @classmethod
    def from_env(cls) -> RuntimeSettings:
        raw_admins = os.getenv("ADMIN_TELEGRAM_IDS", "")
        admin_ids = frozenset(
            int(value.strip()) for value in raw_admins.split(",") if value.strip()
        )
        timezone = os.getenv("COMMUNITY_TIMEZONE", "Asia/Singapore")
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
            database_url=os.getenv("DATABASE_URL", "sqlite:///data/foodleague.sqlite3"),
            community_timezone=ZoneInfo(timezone),
            admin_telegram_ids=admin_ids,
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )

    @property
    def sqlite_path(self) -> Path:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            raise ValueError("Only sqlite:/// DATABASE_URL values are supported in V1.")
        return Path(self.database_url.removeprefix(prefix))
