from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from foodleague_bot.config import DailyGrade, FitnessClass, GameConfig
from foodleague_bot.db.database import Database
from foodleague_bot.db.repositories import Repository, utc_iso
from foodleague_bot.services.builds import BuildCalculator
from foodleague_bot.services.nutrition import NutritionGradeService, NutritionTotals
from foodleague_bot.services.ranks import RankResult, RankService
from foodleague_bot.timeutils import local_date_from_utc, utc_now


@dataclass(frozen=True)
class TodaySummary:
    calories: int
    calorie_target: int
    protein_g: float
    protein_target: int
    projected_grade: DailyGrade
    projected_score: float
    xp_so_far: int
    rank: RankResult
    season_lp: int


@dataclass(frozen=True)
class FinalizedMatch:
    grade: DailyGrade
    daily_xp: int
    base_lp: int
    streak_bonus_lp: int
    afk_penalty_lp: int
    total_lp: int
    streak_count: int
    rank: RankResult


class FoodLeagueService:
    def __init__(
        self,
        database: Database,
        game_config: GameConfig | None = None,
        community_timezone: ZoneInfo | None = None,
    ):
        self.database = database
        self.game_config = game_config or GameConfig()
        self.community_timezone = community_timezone or ZoneInfo("Asia/Singapore")
        self.builds = BuildCalculator(self.game_config)
        self.nutrition = NutritionGradeService(self.game_config)
        self.ranks = RankService(self.game_config)

    def register_user(
        self,
        telegram_user_id: int,
        username: str | None,
        display_name: str | None,
        timezone: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        now = now or utc_now()
        with self.database.transaction() as connection:
            repo = Repository(connection)
            season = repo.get_or_create_default_season(now)
            user = repo.upsert_user(
                telegram_user_id=telegram_user_id,
                username=username,
                display_name=display_name,
                timezone=timezone or self.community_timezone.key,
                now=now,
            )
            return {"user": user, "season": season}

    def enroll_build(
        self,
        telegram_user_id: int,
        fitness_class: FitnessClass,
        calorie_modifier_percent: float | None,
        age: int,
        sex: str,
        height_cm: float,
        weight_kg: float,
        activity_level: str,
        now: datetime | None = None,
        admin_override: bool = False,
    ) -> dict[str, Any]:
        now = now or utc_now()
        modifier = None
        if calorie_modifier_percent is not None:
            modifier = calorie_modifier_percent / 100
        build = self.builds.calculate(
            fitness_class=fitness_class,
            calorie_modifier=modifier,
            age=age,
            sex=sex,
            height_cm=height_cm,
            weight_kg=weight_kg,
            activity_level=activity_level,
        )
        with self.database.transaction() as connection:
            repo = Repository(connection)
            season = repo.get_or_create_default_season(now)
            user = self._get_user_by_telegram_id(repo, telegram_user_id)
            enrollment = repo.save_build(
                user_id=user["id"],
                season=season,
                build=build,
                now=now,
                admin_override=admin_override,
            )
            return {"user": user, "season": season, "enrollment": enrollment}

    def log_food(
        self,
        telegram_user_id: int,
        calories: int,
        protein_g: float,
        carbs_g: float = 0,
        fat_g: float = 0,
        telegram_message_id: int | None = None,
        image_file_id: str | None = None,
        detected_foods: list[dict[str, object]] | None = None,
        confidence: str = "manual",
        logged_at_utc: datetime | None = None,
    ) -> dict[str, Any]:
        logged_at_utc = logged_at_utc or utc_now()
        local_day = local_date_from_utc(logged_at_utc, self.community_timezone)
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, _enrollment = self._active_context(repo, telegram_user_id, logged_at_utc)
            food = repo.create_food_log(
                user_id=user["id"],
                season_id=season["id"],
                local_day=local_day,
                logged_at_utc=logged_at_utc,
                calories=calories,
                protein_g=protein_g,
                carbs_g=carbs_g,
                fat_g=fat_g,
                telegram_message_id=telegram_message_id,
                image_file_id=image_file_id,
                detected_foods=detected_foods,
                confidence=confidence,
            )
            xp_transaction = None
            if calories >= self.game_config.grade.meaningful_log_min_calories:
                xp_transaction = repo.insert_xp_transaction(
                    user_id=user["id"],
                    season_id=season["id"],
                    local_day=local_day,
                    event_type="FIRST_FOOD_LOG",
                    xp_amount=self.game_config.first_food_xp,
                    idempotency_key=f"first-food:{user['id']}:{season['id']}:{local_day.isoformat()}",
                    now=logged_at_utc,
                    related_table="food_logs",
                    related_id=food["id"],
                )
                repo.add_lifetime_xp_once(xp_transaction["id"])
            return {"food": food, "xp_transaction": xp_transaction}

    def record_weight(
        self,
        telegram_user_id: int,
        weight_kg: float,
        telegram_message_id: int | None = None,
        logged_at_utc: datetime | None = None,
    ) -> dict[str, Any]:
        logged_at_utc = logged_at_utc or utc_now()
        local_day = local_date_from_utc(logged_at_utc, self.community_timezone)
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, _enrollment = self._active_context(repo, telegram_user_id, logged_at_utc)
            weight = repo.create_or_update_weight(
                user["id"], season["id"], local_day, logged_at_utc, weight_kg, telegram_message_id
            )
            xp = repo.insert_xp_transaction(
                user["id"],
                season["id"],
                local_day,
                "WEIGHT_CHECKIN",
                self.game_config.weight_xp,
                f"weight:{user['id']}:{season['id']}:{local_day.isoformat()}",
                logged_at_utc,
                related_table="weight_logs",
                related_id=weight["id"],
            )
            repo.add_lifetime_xp_once(xp["id"])
            return {"weight": weight, "xp_transaction": xp}

    def record_gym(
        self,
        telegram_user_id: int,
        telegram_message_id: int | None = None,
        media_file_id: str | None = None,
        verification_result: str = "plausible",
        confidence: str = "low",
        checked_in_at_utc: datetime | None = None,
    ) -> dict[str, Any]:
        checked_in_at_utc = checked_in_at_utc or utc_now()
        local_day = local_date_from_utc(checked_in_at_utc, self.community_timezone)
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, _enrollment = self._active_context(repo, telegram_user_id, checked_in_at_utc)
            gym = repo.create_gym_checkin(
                user_id=user["id"],
                season_id=season["id"],
                local_day=local_day,
                checked_in_at_utc=checked_in_at_utc,
                telegram_message_id=telegram_message_id,
                media_file_id=media_file_id,
                verification_result=verification_result,
                confidence=confidence,
            )
            xp = repo.insert_xp_transaction(
                user["id"],
                season["id"],
                local_day,
                "GYM_CHECKIN",
                self.game_config.gym_xp,
                f"gym:{user['id']}:{season['id']}:{local_day.isoformat()}",
                checked_in_at_utc,
                related_table="gym_checkins",
                related_id=gym["id"],
            )
            repo.add_lifetime_xp_once(xp["id"])
            return {"gym": gym, "xp_transaction": xp}

    def record_steps(
        self,
        telegram_user_id: int,
        detected_steps: int,
        telegram_message_id: int | None = None,
        screenshot_file_id: str | None = None,
        screenshot_date: date | None = None,
        confidence: str = "manual",
        verification_result: str = "plausible",
        checked_in_at_utc: datetime | None = None,
    ) -> dict[str, Any]:
        checked_in_at_utc = checked_in_at_utc or utc_now()
        local_day = local_date_from_utc(checked_in_at_utc, self.community_timezone)
        tier_xp = self._step_tier_xp(detected_steps)
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, _enrollment = self._active_context(repo, telegram_user_id, checked_in_at_utc)
            already_awarded = repo.xp_total_for_day_event(
                user["id"], season["id"], local_day, "STEPS_TIER"
            )
            incremental_xp = max(0, tier_xp - already_awarded)
            step = repo.create_step_checkin(
                user_id=user["id"],
                season_id=season["id"],
                local_day=local_day,
                checked_in_at_utc=checked_in_at_utc,
                telegram_message_id=telegram_message_id,
                screenshot_file_id=screenshot_file_id,
                detected_steps=detected_steps,
                screenshot_date=screenshot_date,
                awarded_tier_xp=tier_xp,
                confidence=confidence,
                verification_result=verification_result,
            )
            xp = None
            if incremental_xp:
                xp = repo.insert_xp_transaction(
                    user["id"],
                    season["id"],
                    local_day,
                    "STEPS_TIER",
                    incremental_xp,
                    f"steps:{user['id']}:{season['id']}:{local_day.isoformat()}:{tier_xp}",
                    checked_in_at_utc,
                    related_table="step_checkins",
                    related_id=step["id"],
                    metadata={"detected_steps": detected_steps, "tier_xp": tier_xp},
                )
                repo.add_lifetime_xp_once(xp["id"])
            return {"steps": step, "xp_transaction": xp, "incremental_xp": incremental_xp}

    def today(self, telegram_user_id: int, at_utc: datetime | None = None) -> TodaySummary:
        at_utc = at_utc or utc_now()
        local_day = local_date_from_utc(at_utc, self.community_timezone)
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, enrollment = self._active_context(repo, telegram_user_id, at_utc)
            totals = repo.food_totals(user["id"], season["id"], local_day)
            grade = self.nutrition.grade_day(
                NutritionTotals(
                    log_count=int(totals["log_count"]),
                    calories=int(totals["calories"]),
                    protein_g=float(totals["protein_g"]),
                    carbs_g=float(totals["carbs_g"]),
                    fat_g=float(totals["fat_g"]),
                ),
                calorie_target=int(enrollment["calorie_target"]),
                protein_target=int(enrollment["protein_target"]),
            )
            xp_so_far = repo.xp_total_for_day(user["id"], season["id"], local_day)
            rank = self.ranks.rank_for_lp(int(enrollment["season_lp"]))
            return TodaySummary(
                calories=int(totals["calories"]),
                calorie_target=int(enrollment["calorie_target"]),
                protein_g=float(totals["protein_g"]),
                protein_target=int(enrollment["protein_target"]),
                projected_grade=grade.grade,
                projected_score=grade.score,
                xp_so_far=xp_so_far,
                rank=rank,
                season_lp=int(enrollment["season_lp"]),
            )

    def finalize_day(
        self,
        telegram_user_id: int,
        local_day: date,
        now: datetime | None = None,
    ) -> FinalizedMatch:
        now = now or utc_now()
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, enrollment = self._active_context(repo, telegram_user_id, now)
            existing = repo.get_daily_match(user["id"], season["id"], local_day)
            if existing is not None:
                return self._finalized_from_row(existing, int(enrollment["season_lp"]))

            totals_row = repo.food_totals(user["id"], season["id"], local_day)
            totals = NutritionTotals(
                log_count=int(totals_row["log_count"]),
                calories=int(totals_row["calories"]),
                protein_g=float(totals_row["protein_g"]),
                carbs_g=float(totals_row["carbs_g"]),
                fat_g=float(totals_row["fat_g"]),
            )
            grade_result = self.nutrition.grade_day(
                totals,
                calorie_target=int(enrollment["calorie_target"]),
                protein_target=int(enrollment["protein_target"]),
            )
            grade_xp = self.game_config.grade_xp[grade_result.grade]
            if grade_xp:
                xp = repo.insert_xp_transaction(
                    user["id"],
                    season["id"],
                    local_day,
                    f"DAILY_GRADE_{grade_result.grade.value}",
                    grade_xp,
                    f"daily-grade:{user['id']}:{season['id']}:{local_day.isoformat()}",
                    now,
                    metadata={"score": grade_result.score},
                )
                repo.add_lifetime_xp_once(xp["id"])

            daily_xp = repo.xp_total_for_day(user["id"], season["id"], local_day)
            base_lp = daily_xp // self.game_config.xp_per_lp
            streak_count = self._next_streak(repo, user["id"], season["id"], local_day, grade_result.grade)
            streak_bonus = self._streak_bonus(streak_count) if grade_result.grade != DailyGrade.AFK else 0
            afk_penalty = self._afk_penalty(repo, user["id"], season["id"], local_day, grade_result.grade)
            total_lp = base_lp + streak_bonus + afk_penalty

            lp = repo.insert_lp_transaction(
                user["id"],
                season["id"],
                local_day,
                "DAILY_MATCH_FINALIZATION",
                total_lp,
                f"daily-lp:{user['id']}:{season['id']}:{local_day.isoformat()}",
                now,
                metadata={
                    "daily_xp": daily_xp,
                    "base_lp": base_lp,
                    "streak_bonus_lp": streak_bonus,
                    "afk_penalty_lp": afk_penalty,
                },
            )
            match = repo.upsert_daily_match(
                user_id=user["id"],
                season_id=season["id"],
                local_day=local_day,
                grade=grade_result.grade,
                complete_day=grade_result.complete_day,
                calories=totals.calories,
                protein_g=totals.protein_g,
                adherence_score=grade_result.score,
                daily_xp=daily_xp,
                base_lp=base_lp,
                streak_bonus_lp=streak_bonus,
                afk_penalty_lp=afk_penalty,
                total_lp=int(lp["lp_amount"]),
                streak_count=streak_count,
                now=now,
            )
            season_lp = repo.recompute_season_lp(user["id"], season["id"], self.game_config.min_season_lp)
            repo.set_enrollment_progress(user["id"], season["id"], season_lp, streak_count, now)
            rank = self.ranks.rank_for_lp(season_lp)
            connection.execute(
                """
                INSERT INTO rank_history (
                    user_id, season_id, local_date, rank_name, division_lp, total_lp, created_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["id"],
                    season["id"],
                    local_day.isoformat(),
                    rank.rank_name,
                    rank.division_lp,
                    rank.total_lp,
                    utc_iso(now),
                ),
            )
            return self._finalized_from_row(match, season_lp)

    def profile(self, telegram_user_id: int, now: datetime | None = None) -> dict[str, Any]:
        now = now or utc_now()
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, enrollment = self._active_context(repo, telegram_user_id, now)
            profile = connection.execute(
                "SELECT * FROM player_profiles WHERE user_id = ?", (user["id"],)
            ).fetchone()
            rank = self.ranks.rank_for_lp(int(enrollment["season_lp"]))
            return {
                "user": user,
                "season": season,
                "enrollment": enrollment,
                "profile": dict(profile) if profile else {},
                "rank": rank,
            }

    def _active_context(
        self, repo: Repository, telegram_user_id: int, at_utc: datetime
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        season = repo.get_or_create_default_season(at_utc)
        user = self._get_user_by_telegram_id(repo, telegram_user_id)
        enrollment = repo.get_enrollment(user["id"], season["id"])
        if enrollment is None:
            raise LookupError("Choose your Class and Build first with /build.")
        return user, season, enrollment

    def _get_user_by_telegram_id(self, repo: Repository, telegram_user_id: int) -> dict[str, Any]:
        row = repo.connection.execute(
            "SELECT * FROM users WHERE telegram_user_id = ?", (telegram_user_id,)
        ).fetchone()
        if row is None:
            registered = repo.upsert_user(
                telegram_user_id=telegram_user_id,
                username=None,
                display_name=None,
                timezone=self.community_timezone.key,
                now=utc_now(),
            )
            return registered
        return dict(row)

    def _step_tier_xp(self, steps: int) -> int:
        awarded = 0
        for threshold, xp in self.game_config.step_tiers:
            if steps >= threshold:
                awarded = xp
        return awarded

    def _streak_bonus(self, streak_count: int) -> int:
        bonus = 0
        for threshold, lp in self.game_config.streak_lp_tiers:
            if streak_count >= threshold:
                bonus = lp
        return bonus

    def _next_streak(
        self,
        repo: Repository,
        user_id: int,
        season_id: int,
        local_day: date,
        grade: DailyGrade,
    ) -> int:
        if grade == DailyGrade.AFK:
            return 0
        previous = repo.latest_match_before(user_id, season_id, local_day)
        if previous is None:
            return 1
        previous_day = date.fromisoformat(previous["local_date"])
        if previous_day != local_day - timedelta(days=1):
            return 1
        return int(previous["streak_count"]) + 1 if previous["grade"] != DailyGrade.AFK.value else 1

    def _afk_penalty(
        self,
        repo: Repository,
        user_id: int,
        season_id: int,
        local_day: date,
        grade: DailyGrade,
    ) -> int:
        if grade != DailyGrade.AFK:
            return 0
        consecutive_before = repo.count_consecutive_afk_before(user_id, season_id, local_day)
        return self.game_config.afk_penalty_lp if consecutive_before >= 1 else 0

    def _finalized_from_row(self, row: dict[str, Any], season_lp: int) -> FinalizedMatch:
        rank = self.ranks.rank_for_lp(season_lp)
        return FinalizedMatch(
            grade=DailyGrade(row["grade"]),
            daily_xp=int(row["daily_xp"]),
            base_lp=int(row["base_lp"]),
            streak_bonus_lp=int(row["streak_bonus_lp"]),
            afk_penalty_lp=int(row["afk_penalty_lp"]),
            total_lp=int(row["total_lp"]),
            streak_count=int(row["streak_count"]),
            rank=rank,
        )
