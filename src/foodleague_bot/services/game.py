from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from foodleague_bot.config import DailyGrade, FitnessClass, GameConfig
from foodleague_bot.db.database import Database
from foodleague_bot.db.repositories import Repository, utc_iso
from foodleague_bot.services.builds import BuildCalculator
from foodleague_bot.services.nutrition import NutritionGradeService
from foodleague_bot.services.ranks import RankResult, RankService
from foodleague_bot.timeutils import local_date_from_utc, utc_now

from . import seasons, settlement
from .league import award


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
    pending_lp: int
    activities: dict
    steps: int
    streak: int
    shields: int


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

    def season(self, repo, now):
        return seasons.current(repo, now, self.community_timezone, self.game_config)

    def settle(self, now=None):
        settlement.settle(self, now or utc_now())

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
            season = self.season(repo, now)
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
        protein_target: int | None = None,
        next_season: bool = False,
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
            season = self.season(repo, now)
            user = self._get_user_by_telegram_id(repo, telegram_user_id)
            if protein_target is not None:
                if not 0 < protein_target <= 1000:
                    raise ValueError("Invalid protein target")
                build = replace(
                    build, protein_target=protein_target, protein_formula_version="personal"
                )
            if next_season:
                connection.execute(
                    "INSERT OR REPLACE INTO next_builds VALUES(?,?,?)",
                    (user["id"], season["id"], json.dumps(asdict(build))),
                )
                return {"user": user, "season": season, "build": build}
            enrollment = repo.save_build(
                user_id=user["id"],
                season=season,
                build=build,
                now=now,
                admin_override=admin_override,
            )
            connection.execute(
                "INSERT OR REPLACE INTO targets VALUES(?,?,?,?,?,?,?)",
                (
                    user["id"],
                    season["id"],
                    str(now.astimezone(self.community_timezone).date()),
                    build.calorie_target,
                    build.protein_target,
                    weight_kg,
                    "build",
                ),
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
            user, season, _enrollment = self._open_context(repo, telegram_user_id, logged_at_utc)
            validate_food(calories, protein_g, carbs_g, fat_g)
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
            if food["local_date"] != str(local_day) or food["deleted"]:
                raise ValueError("This submission has already been processed.")
            if not repo.xp_total_for_day_event(
                user["id"], season["id"], local_day, "FIRST_FOOD_LOG"
            ):
                award(connection, user["id"], season["id"], "First Blood", utc_iso(logged_at_utc))
                xp_transaction = repo.insert_xp_transaction(
                    user_id=user["id"],
                    season_id=season["id"],
                    local_day=local_day,
                    event_type="FIRST_FOOD_LOG",
                    xp_amount=season["config"].first_food_xp,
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
            user, season, _enrollment = self._open_context(repo, telegram_user_id, logged_at_utc)
            if not 0 < weight_kg <= 700:
                raise ValueError("Invalid weight")
            weight = repo.create_or_update_weight(
                user["id"], season["id"], local_day, logged_at_utc, weight_kg, telegram_message_id
            )
            xp = repo.insert_xp_transaction(
                user["id"],
                season["id"],
                local_day,
                "WEIGHT_CHECKIN",
                season["config"].weight_xp,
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
            user, season, _enrollment = self._open_context(
                repo, telegram_user_id, checked_in_at_utc
            )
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
            if gym["local_date"] != str(local_day):
                raise ValueError("This photo was already recorded.")
            xp = repo.insert_xp_transaction(
                user["id"],
                season["id"],
                local_day,
                "GYM_CHECKIN",
                season["config"].gym_xp,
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
        if not 0 <= detected_steps <= 1000000 or screenshot_date not in (None, local_day):
            raise ValueError("Provide today's dated step screenshot and valid count.")
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, _enrollment = self._open_context(
                repo, telegram_user_id, checked_in_at_utc
            )
            tier_xp = max(
                (xp for limit, xp in season["config"].step_tiers if detected_steps >= limit),
                default=0,
            )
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
            if step["local_date"] != str(local_day) or step["detected_steps"] != detected_steps:
                raise ValueError("This screenshot was already recorded.")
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
            u, s = user["id"], season["id"]
            m, _state, target = settlement.project(repo, enrollment, local_day, season["config"])
            args = (u, s, str(local_day))
            events = dict(
                connection.execute(
                    "SELECT event_type,sum(xp_amount) FROM xp_transactions WHERE user_id=? AND season_id=? AND local_date=? GROUP BY event_type",
                    args,
                )
            )
            steps = connection.execute(
                "SELECT coalesce(max(detected_steps),0) FROM step_checkins WHERE user_id=? AND season_id=? AND local_date=?",
                args,
            ).fetchone()[0]
            return TodaySummary(
                m["calories"],
                target[0],
                m["protein_g"],
                target[1],
                m["grade"],
                m["adherence_score"],
                sum(events.values()),
                RankService(season["config"]).rank_for_lp(enrollment["season_lp"]),
                enrollment["season_lp"],
                m["total_lp"],
                events,
                steps,
                enrollment["current_streak"],
                settlement.previous(connection, u, s, local_day)["shields"],
            )

    def finalize_day(self, telegram_user_id, local_day, now=None):
        now = now or utc_now()
        if local_day >= now.astimezone(self.community_timezone).date():
            raise ValueError("Matches close at midnight.")
        self.settle(now)
        with self.database.transaction() as db:
            row = db.execute(
                """SELECT m.*,r.rank_name,r.division_lp,r.total_lp balance FROM daily_matches m
            JOIN rank_history r USING(user_id,season_id,local_date) JOIN users u ON u.id=m.user_id
            WHERE u.telegram_user_id=? AND m.local_date=?""",
                (telegram_user_id, str(local_day)),
            ).fetchone()
            if not row:
                raise LookupError("No match on that date")
            return FinalizedMatch(
                DailyGrade(row["grade"]),
                row["daily_xp"],
                row["base_lp"],
                row["streak_bonus_lp"],
                row["afk_penalty_lp"],
                row["total_lp"],
                row["streak_count"],
                RankResult(row["rank_name"], row["division_lp"], row["balance"]),
            )

    def profile(self, telegram_user_id: int, now: datetime | None = None) -> dict[str, Any]:
        now = now or utc_now()
        with self.database.transaction() as connection:
            repo = Repository(connection)
            user, season, enrollment = self._active_context(repo, telegram_user_id, now)
            profile = connection.execute(
                "SELECT * FROM player_profiles WHERE user_id = ?", (user["id"],)
            ).fetchone()
            rank = RankService(season["config"]).rank_for_lp(int(enrollment["season_lp"]))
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
        season = self.season(repo, at_utc)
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

    def _open_context(self, repo, telegram_user_id, at):
        user, season, e = self._active_context(repo, telegram_user_id, at)
        d = at.astimezone(self.community_timezone).date()
        if repo.get_daily_match(user["id"], season["id"], d) or settlement.paused(
            repo.connection, user["id"], d
        ):
            raise ValueError("Match closed or paused.")
        return user, season, e

    def change_food(self, tg, meal, values=None, now=None):
        now = now or utc_now()
        d = now.astimezone(self.community_timezone).date()
        with self.database.transaction() as db:
            repo = Repository(db)
            user, season, _ = self._open_context(repo, tg, now)
            args = (user["id"], season["id"], str(d))
            row = db.execute(
                "SELECT * FROM food_logs WHERE user_id=? AND season_id=? AND local_date=? AND id=? AND deleted=0",
                (*args, meal),
            ).fetchone()
            if not row:
                raise ValueError("Select one of today's /meals.")
            rewrite_food(db, row, values, now)
            if not repo.food_totals(user["id"], season["id"], d)["log_count"]:
                remove_xp(db, args, "FIRST_FOOD_LOG")


def validate_food(kcal, protein, carbs, fat):
    if not 0 < kcal <= 100000 or not all(0 <= x <= 10000 for x in (protein, carbs, fat)):
        raise ValueError("Enter positive calories and nonnegative macros.")


def rewrite_food(db, row, values, now):
    if values:
        validate_food(*values)
    original = [row[k] for k in ("calories", "protein_g", "carbs_g", "fat_g")]
    audit = json.loads(row["audit_json"]) + [{"at": utc_iso(now), "before": original}]
    db.execute(
        """UPDATE food_logs SET calories=?,protein_g=?,carbs_g=?,fat_g=?,edited=1,deleted=?,updated_at_utc=?,audit_json=? WHERE id=?""",
        (*(values or original), int(not values), utc_iso(now), json.dumps(audit), row["id"]),
    )


def remove_xp(db, args, pattern):
    records = db.execute(
        "DELETE FROM xp_transactions WHERE user_id=? AND season_id=? AND local_date=? AND event_type LIKE ? RETURNING xp_amount",
        (*args, pattern),
    ).fetchall()
    db.execute(
        "UPDATE player_profiles SET lifetime_xp=lifetime_xp-? WHERE user_id=?",
        (sum(r[0] for r in records), args[0]),
    )
