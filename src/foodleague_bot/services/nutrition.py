from __future__ import annotations

from dataclasses import dataclass

from foodleague_bot.config import DailyGrade, GameConfig


@dataclass(frozen=True)
class NutritionTotals:
    log_count: int
    calories: int
    protein_g: float
    carbs_g: float = 0
    fat_g: float = 0


@dataclass(frozen=True)
class GradeResult:
    grade: DailyGrade
    score: float
    complete_day: bool
    calorie_score: float
    protein_score: float
    secondary_macro_score: float
    completeness_score: float


class NutritionGradeService:
    def __init__(self, config: GameConfig):
        self.config = config

    def grade_day(
        self,
        totals: NutritionTotals,
        calorie_target: int,
        protein_target: int,
    ) -> GradeResult:
        grade_config = self.config.grade
        complete_day = self._is_complete_day(totals, calorie_target)
        if not complete_day:
            return GradeResult(
                grade=DailyGrade.AFK,
                score=0,
                complete_day=False,
                calorie_score=0,
                protein_score=0,
                secondary_macro_score=0,
                completeness_score=0,
            )

        calorie_score = self._calorie_score(totals.calories, calorie_target)
        protein_score = self._protein_score(totals.protein_g, protein_target)
        secondary_macro_score = 100 if totals.carbs_g > 0 or totals.fat_g > 0 else 75
        completeness_score = min(100, 65 + (totals.log_count * 20))
        score = (
            calorie_score * grade_config.calorie_weight
            + protein_score * grade_config.protein_weight
            + secondary_macro_score * grade_config.secondary_macro_weight
            + completeness_score * grade_config.completeness_weight
        )
        return GradeResult(
            grade=self._score_to_grade(score),
            score=round(score, 2),
            complete_day=True,
            calorie_score=round(calorie_score, 2),
            protein_score=round(protein_score, 2),
            secondary_macro_score=secondary_macro_score,
            completeness_score=round(completeness_score, 2),
        )

    def _is_complete_day(self, totals: NutritionTotals, calorie_target: int) -> bool:
        grade_config = self.config.grade
        return (
            totals.log_count >= grade_config.complete_day_min_food_logs
            and totals.calories >= grade_config.meaningful_log_min_calories
            and totals.calories >= calorie_target * grade_config.complete_day_min_calorie_ratio
        )

    def _calorie_score(self, calories: int, target: int) -> float:
        grade_config = self.config.grade
        if target <= 0:
            return 0
        ratio = calories / target
        if ratio < grade_config.extreme_under_eating_ratio:
            return min(
                grade_config.extreme_under_eating_max_calorie_score,
                max(0, ratio / grade_config.extreme_under_eating_ratio * 55),
            )
        if grade_config.calorie_full_score_min_ratio <= ratio <= grade_config.calorie_full_score_max_ratio:
            return 100
        if ratio < grade_config.calorie_full_score_min_ratio:
            span = grade_config.calorie_full_score_min_ratio - grade_config.extreme_under_eating_ratio
            return 60 + ((ratio - grade_config.extreme_under_eating_ratio) / span * 40)
        overage = ratio - grade_config.calorie_full_score_max_ratio
        return max(0, 100 - (overage / 0.50 * 100))

    @staticmethod
    def _protein_score(protein_g: float, target: int) -> float:
        if target <= 0:
            return 0
        ratio = protein_g / target
        if ratio >= 1:
            return 100
        if ratio >= 0.9:
            return 90 + ((ratio - 0.9) / 0.1 * 10)
        if ratio >= 0.8:
            return 75 + ((ratio - 0.8) / 0.1 * 15)
        return max(0, ratio / 0.8 * 75)

    def _score_to_grade(self, score: float) -> DailyGrade:
        thresholds = self.config.grade.thresholds
        if score >= thresholds[DailyGrade.S]:
            return DailyGrade.S
        if score >= thresholds[DailyGrade.A]:
            return DailyGrade.A
        if score >= thresholds[DailyGrade.B]:
            return DailyGrade.B
        return DailyGrade.C
