from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from foodleague_bot.config import DailyGrade, FitnessClass


def utc_iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("UTC datetime values must be timezone-aware.")
    return value.astimezone(UTC).isoformat()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


@dataclass(frozen=True)
class BuildInput:
    fitness_class: FitnessClass
    calorie_modifier: float
    age: int
    sex: str
    height_cm: float
    weight_kg: float
    activity_level: str
    bmr: float
    maintenance_calories: float
    calorie_target: int
    protein_target: int
    build_formula_version: str
    protein_formula_version: str


class Repository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def upsert_user(
        self,
        telegram_user_id: int,
        username: str | None,
        display_name: str | None,
        timezone: str,
        now: datetime,
    ) -> dict[str, Any]:
        timestamp = utc_iso(now)
        self.connection.execute(
            """
            INSERT INTO users (
                telegram_user_id, username, display_name, timezone, created_at_utc, updated_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(telegram_user_id) DO UPDATE SET
                username = excluded.username,
                display_name = excluded.display_name,
                timezone = excluded.timezone,
                updated_at_utc = excluded.updated_at_utc
            """,
            (telegram_user_id, username, display_name, timezone, timestamp, timestamp),
        )
        user = self.connection.execute(
            "SELECT * FROM users WHERE telegram_user_id = ?", (telegram_user_id,)
        ).fetchone()
        assert user is not None
        self.connection.execute(
            """
            INSERT OR IGNORE INTO player_profiles (user_id, created_at_utc, updated_at_utc)
            VALUES (?, ?, ?)
            """,
            (user["id"], timestamp, timestamp),
        )
        return dict(user)

    def create_season(
        self,
        name: str,
        starts_at_utc: datetime,
        ends_at_utc: datetime,
        active: bool,
        now: datetime,
    ) -> dict[str, Any]:
        timestamp = utc_iso(now)
        self.connection.execute(
            """
            INSERT INTO seasons (name, starts_at_utc, ends_at_utc, active, created_at_utc, updated_at_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, utc_iso(starts_at_utc), utc_iso(ends_at_utc), int(active), timestamp, timestamp),
        )
        return dict(
            self.connection.execute("SELECT * FROM seasons WHERE name = ?", (name,)).fetchone()
        )

    def get_active_season(self, at_utc: datetime) -> dict[str, Any] | None:
        timestamp = utc_iso(at_utc)
        return row_to_dict(
            self.connection.execute(
                """
                SELECT * FROM seasons
                WHERE active = 1 AND starts_at_utc <= ? AND ends_at_utc >= ?
                ORDER BY starts_at_utc DESC
                LIMIT 1
                """,
                (timestamp, timestamp),
            ).fetchone()
        )

    def get_or_create_default_season(self, now: datetime) -> dict[str, Any]:
        existing = self.get_active_season(now)
        if existing is not None:
            return existing
        start = datetime(now.year, now.month, now.day, tzinfo=UTC)
        end = start.replace(year=start.year + 1)
        return self.create_season("Season 1", start, end, True, now)

    def get_season(self, season_id: int) -> dict[str, Any] | None:
        return row_to_dict(
            self.connection.execute("SELECT * FROM seasons WHERE id = ?", (season_id,)).fetchone()
        )

    def get_enrollment(self, user_id: int, season_id: int) -> dict[str, Any] | None:
        return row_to_dict(
            self.connection.execute(
                "SELECT * FROM season_enrollments WHERE user_id = ? AND season_id = ?",
                (user_id, season_id),
            ).fetchone()
        )

    def save_build(
        self,
        user_id: int,
        season: Mapping[str, Any],
        build: BuildInput,
        now: datetime,
        admin_override: bool = False,
    ) -> dict[str, Any]:
        existing = self.get_enrollment(user_id, int(season["id"]))
        season_started = season["starts_at_utc"] <= utc_iso(now)
        if existing and existing["locked_at_utc"] and season_started and not admin_override:
            raise PermissionError("Class and Build are locked for the active Season.")

        timestamp = utc_iso(now)
        locked_at = timestamp if season_started else None
        self.connection.execute(
            """
            INSERT INTO season_enrollments (
                user_id, season_id, class_name, calorie_modifier, bmr, maintenance_calories,
                calorie_target, protein_target, build_formula_version, protein_formula_version,
                locked_at_utc, created_at_utc, updated_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, season_id) DO UPDATE SET
                class_name = excluded.class_name,
                calorie_modifier = excluded.calorie_modifier,
                bmr = excluded.bmr,
                maintenance_calories = excluded.maintenance_calories,
                calorie_target = excluded.calorie_target,
                protein_target = excluded.protein_target,
                build_formula_version = excluded.build_formula_version,
                protein_formula_version = excluded.protein_formula_version,
                locked_at_utc = COALESCE(season_enrollments.locked_at_utc, excluded.locked_at_utc),
                updated_at_utc = excluded.updated_at_utc
            """,
            (
                user_id,
                season["id"],
                build.fitness_class.value,
                build.calorie_modifier,
                build.bmr,
                build.maintenance_calories,
                build.calorie_target,
                build.protein_target,
                build.build_formula_version,
                build.protein_formula_version,
                locked_at,
                timestamp,
                timestamp,
            ),
        )
        self.connection.execute(
            """
            UPDATE player_profiles
            SET age = ?, sex = ?, height_cm = ?, weight_kg = ?, activity_level = ?, updated_at_utc = ?
            WHERE user_id = ?
            """,
            (
                build.age,
                build.sex,
                build.height_cm,
                build.weight_kg,
                build.activity_level,
                timestamp,
                user_id,
            ),
        )
        enrollment = self.get_enrollment(user_id, int(season["id"]))
        assert enrollment is not None
        return enrollment

    def insert_xp_transaction(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        event_type: str,
        xp_amount: int,
        idempotency_key: str,
        now: datetime,
        related_table: str | None = None,
        related_id: int | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.connection.execute(
            """
            INSERT OR IGNORE INTO xp_transactions (
                user_id, season_id, local_date, event_type, xp_amount, related_table,
                related_id, idempotency_key, metadata_json, created_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                season_id,
                local_day.isoformat(),
                event_type,
                xp_amount,
                related_table,
                related_id,
                idempotency_key,
                json.dumps(dict(metadata or {}), sort_keys=True),
                utc_iso(now),
            ),
        )
        transaction = self.connection.execute(
            "SELECT * FROM xp_transactions WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        assert transaction is not None
        return dict(transaction)

    def insert_lp_transaction(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        event_type: str,
        lp_amount: int,
        idempotency_key: str,
        now: datetime,
        related_table: str | None = None,
        related_id: int | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.connection.execute(
            """
            INSERT OR IGNORE INTO lp_transactions (
                user_id, season_id, local_date, event_type, lp_amount, related_table,
                related_id, idempotency_key, metadata_json, created_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                season_id,
                local_day.isoformat(),
                event_type,
                lp_amount,
                related_table,
                related_id,
                idempotency_key,
                json.dumps(dict(metadata or {}), sort_keys=True),
                utc_iso(now),
            ),
        )
        transaction = self.connection.execute(
            "SELECT * FROM lp_transactions WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        assert transaction is not None
        return dict(transaction)

    def add_lifetime_xp_once(self, xp_transaction_id: int) -> None:
        transaction = self.connection.execute(
            """
            SELECT xp.*
            FROM xp_transactions xp
            WHERE xp.id = ?
            """,
            (xp_transaction_id,),
        ).fetchone()
        if transaction is None:
            return
        inserted = self.connection.execute(
            """
            INSERT OR IGNORE INTO lifetime_xp_applied (xp_transaction_id, applied_at_utc)
            VALUES (?, ?)
            """,
            (xp_transaction_id, transaction["created_at_utc"]),
        ).rowcount
        if inserted:
            self.connection.execute(
                """
                UPDATE player_profiles
                SET lifetime_xp = lifetime_xp + ?, updated_at_utc = ?
                WHERE user_id = ?
                """,
                (transaction["xp_amount"], transaction["created_at_utc"], transaction["user_id"]),
            )

    def create_food_log(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        logged_at_utc: datetime,
        calories: int,
        protein_g: float,
        carbs_g: float = 0,
        fat_g: float = 0,
        telegram_message_id: int | None = None,
        image_file_id: str | None = None,
        detected_foods: list[Mapping[str, Any]] | None = None,
        confidence: str = "manual",
    ) -> dict[str, Any]:
        timestamp = utc_iso(logged_at_utc)
        self.connection.execute(
            """
            INSERT OR IGNORE INTO food_logs (
                user_id, season_id, logged_at_utc, local_date, telegram_message_id, image_file_id,
                detected_foods_json, calories, protein_g, carbs_g, fat_g, confidence,
                created_at_utc, updated_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                season_id,
                timestamp,
                local_day.isoformat(),
                telegram_message_id,
                image_file_id,
                json.dumps(detected_foods or [], sort_keys=True),
                calories,
                protein_g,
                carbs_g,
                fat_g,
                confidence,
                timestamp,
                timestamp,
            ),
        )
        if telegram_message_id is not None:
            row = self.connection.execute(
                "SELECT * FROM food_logs WHERE user_id = ? AND telegram_message_id = ?",
                (user_id, telegram_message_id),
            ).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM food_logs WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
        assert row is not None
        return dict(row)

    def food_totals(self, user_id: int, season_id: int, local_day: date) -> dict[str, Any]:
        row = self.connection.execute(
            """
            SELECT
                COUNT(*) AS log_count,
                COALESCE(SUM(calories), 0) AS calories,
                COALESCE(SUM(protein_g), 0) AS protein_g,
                COALESCE(SUM(carbs_g), 0) AS carbs_g,
                COALESCE(SUM(fat_g), 0) AS fat_g
            FROM food_logs
            WHERE user_id = ? AND season_id = ? AND local_date = ? AND deleted = 0 AND confirmed = 1
            """,
            (user_id, season_id, local_day.isoformat()),
        ).fetchone()
        assert row is not None
        return dict(row)

    def create_or_update_weight(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        logged_at_utc: datetime,
        weight_kg: float,
        telegram_message_id: int | None,
    ) -> dict[str, Any]:
        timestamp = utc_iso(logged_at_utc)
        self.connection.execute(
            """
            INSERT INTO weight_logs (
                user_id, season_id, logged_at_utc, local_date, telegram_message_id,
                weight_kg, created_at_utc, updated_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, season_id, local_date) DO UPDATE SET
                weight_kg = excluded.weight_kg,
                telegram_message_id = COALESCE(excluded.telegram_message_id, weight_logs.telegram_message_id),
                updated_at_utc = excluded.updated_at_utc
            """,
            (
                user_id,
                season_id,
                timestamp,
                local_day.isoformat(),
                telegram_message_id,
                weight_kg,
                timestamp,
                timestamp,
            ),
        )
        row = self.connection.execute(
            """
            SELECT * FROM weight_logs
            WHERE user_id = ? AND season_id = ? AND local_date = ?
            """,
            (user_id, season_id, local_day.isoformat()),
        ).fetchone()
        assert row is not None
        return dict(row)

    def create_gym_checkin(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        checked_in_at_utc: datetime,
        telegram_message_id: int | None,
        media_file_id: str | None,
        verification_result: str,
        confidence: str,
    ) -> dict[str, Any]:
        timestamp = utc_iso(checked_in_at_utc)
        self.connection.execute(
            """
            INSERT OR IGNORE INTO gym_checkins (
                user_id, season_id, checked_in_at_utc, local_date, telegram_message_id,
                media_file_id, verification_result, confidence, created_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                season_id,
                timestamp,
                local_day.isoformat(),
                telegram_message_id,
                media_file_id,
                verification_result,
                confidence,
                timestamp,
            ),
        )
        if telegram_message_id is None:
            row = self.connection.execute(
                "SELECT * FROM gym_checkins WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM gym_checkins WHERE user_id = ? AND telegram_message_id = ?",
                (user_id, telegram_message_id),
            ).fetchone()
        assert row is not None
        return dict(row)

    def create_step_checkin(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        checked_in_at_utc: datetime,
        telegram_message_id: int | None,
        screenshot_file_id: str | None,
        detected_steps: int,
        screenshot_date: date | None,
        awarded_tier_xp: int,
        confidence: str,
        verification_result: str,
    ) -> dict[str, Any]:
        timestamp = utc_iso(checked_in_at_utc)
        self.connection.execute(
            """
            INSERT OR IGNORE INTO step_checkins (
                user_id, season_id, checked_in_at_utc, local_date, telegram_message_id,
                screenshot_file_id, detected_steps, screenshot_date, awarded_tier_xp,
                confidence, verification_result, created_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                season_id,
                timestamp,
                local_day.isoformat(),
                telegram_message_id,
                screenshot_file_id,
                detected_steps,
                screenshot_date.isoformat() if screenshot_date else None,
                awarded_tier_xp,
                confidence,
                verification_result,
                timestamp,
            ),
        )
        if telegram_message_id is None:
            row = self.connection.execute(
                "SELECT * FROM step_checkins WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
        else:
            row = self.connection.execute(
                "SELECT * FROM step_checkins WHERE user_id = ? AND telegram_message_id = ?",
                (user_id, telegram_message_id),
            ).fetchone()
        assert row is not None
        return dict(row)

    def xp_total_for_day(self, user_id: int, season_id: int, local_day: date) -> int:
        row = self.connection.execute(
            """
            SELECT COALESCE(SUM(xp_amount), 0) AS total
            FROM xp_transactions
            WHERE user_id = ? AND season_id = ? AND local_date = ?
            """,
            (user_id, season_id, local_day.isoformat()),
        ).fetchone()
        assert row is not None
        return int(row["total"])

    def xp_total_for_day_event(self, user_id: int, season_id: int, local_day: date, event: str) -> int:
        row = self.connection.execute(
            """
            SELECT COALESCE(SUM(xp_amount), 0) AS total
            FROM xp_transactions
            WHERE user_id = ? AND season_id = ? AND local_date = ? AND event_type = ?
            """,
            (user_id, season_id, local_day.isoformat(), event),
        ).fetchone()
        assert row is not None
        return int(row["total"])

    def get_daily_match(self, user_id: int, season_id: int, local_day: date) -> dict[str, Any] | None:
        return row_to_dict(
            self.connection.execute(
                """
                SELECT * FROM daily_matches
                WHERE user_id = ? AND season_id = ? AND local_date = ?
                """,
                (user_id, season_id, local_day.isoformat()),
            ).fetchone()
        )

    def latest_match_before(
        self, user_id: int, season_id: int, local_day: date
    ) -> dict[str, Any] | None:
        return row_to_dict(
            self.connection.execute(
                """
                SELECT * FROM daily_matches
                WHERE user_id = ? AND season_id = ? AND local_date < ?
                ORDER BY local_date DESC
                LIMIT 1
                """,
                (user_id, season_id, local_day.isoformat()),
            ).fetchone()
        )

    def count_consecutive_afk_before(self, user_id: int, season_id: int, local_day: date) -> int:
        rows = self.connection.execute(
            """
            SELECT grade FROM daily_matches
            WHERE user_id = ? AND season_id = ? AND local_date < ?
            ORDER BY local_date DESC
            """,
            (user_id, season_id, local_day.isoformat()),
        ).fetchall()
        count = 0
        for row in rows:
            if row["grade"] != DailyGrade.AFK.value:
                break
            count += 1
        return count

    def upsert_daily_match(
        self,
        user_id: int,
        season_id: int,
        local_day: date,
        grade: DailyGrade,
        complete_day: bool,
        calories: int,
        protein_g: float,
        adherence_score: float,
        daily_xp: int,
        base_lp: int,
        streak_bonus_lp: int,
        afk_penalty_lp: int,
        total_lp: int,
        streak_count: int,
        now: datetime,
    ) -> dict[str, Any]:
        timestamp = utc_iso(now)
        self.connection.execute(
            """
            INSERT INTO daily_matches (
                user_id, season_id, local_date, grade, complete_day, calories, protein_g,
                adherence_score, daily_xp, base_lp, streak_bonus_lp, afk_penalty_lp,
                total_lp, streak_count, finalized_at_utc, created_at_utc, updated_at_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, season_id, local_date) DO UPDATE SET
                grade = excluded.grade,
                complete_day = excluded.complete_day,
                calories = excluded.calories,
                protein_g = excluded.protein_g,
                adherence_score = excluded.adherence_score,
                daily_xp = excluded.daily_xp,
                base_lp = excluded.base_lp,
                streak_bonus_lp = excluded.streak_bonus_lp,
                afk_penalty_lp = excluded.afk_penalty_lp,
                total_lp = excluded.total_lp,
                streak_count = excluded.streak_count,
                finalized_at_utc = excluded.finalized_at_utc,
                updated_at_utc = excluded.updated_at_utc
            """,
            (
                user_id,
                season_id,
                local_day.isoformat(),
                grade.value,
                int(complete_day),
                calories,
                protein_g,
                adherence_score,
                daily_xp,
                base_lp,
                streak_bonus_lp,
                afk_penalty_lp,
                total_lp,
                streak_count,
                timestamp,
                timestamp,
                timestamp,
            ),
        )
        match = self.get_daily_match(user_id, season_id, local_day)
        assert match is not None
        return match

    def set_enrollment_progress(
        self, user_id: int, season_id: int, season_lp: int, current_streak: int, now: datetime
    ) -> None:
        timestamp = utc_iso(now)
        self.connection.execute(
            """
            UPDATE season_enrollments
            SET season_lp = ?, current_streak = ?, updated_at_utc = ?
            WHERE user_id = ? AND season_id = ?
            """,
            (season_lp, current_streak, timestamp, user_id, season_id),
        )
        self.connection.execute(
            """
            UPDATE player_profiles
            SET best_streak = MAX(best_streak, ?), updated_at_utc = ?
            WHERE user_id = ?
            """,
            (current_streak, timestamp, user_id),
        )

    def recompute_season_lp(self, user_id: int, season_id: int, min_lp: int) -> int:
        row = self.connection.execute(
            """
            SELECT COALESCE(SUM(lp_amount), 0) AS total
            FROM lp_transactions
            WHERE user_id = ? AND season_id = ?
            """,
            (user_id, season_id),
        ).fetchone()
        assert row is not None
        return max(min_lp, int(row["total"]))
