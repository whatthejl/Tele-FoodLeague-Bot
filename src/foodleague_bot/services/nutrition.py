from __future__ import annotations

import itertools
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


class NutritionGradeService:
    def __init__(self, config: GameConfig):
        self.config = config

    def grade_day(
        self, totals: NutritionTotals, calorie_target: int, protein_target: int
    ) -> GradeResult:
        if not totals.log_count:
            return GradeResult(DailyGrade.AFK, 0, False, 0, 0)
        cfg = self.config.grade
        deviation = abs(totals.calories - calorie_target) * 100 / calorie_target
        calories = 0.0
        anchors = [(0, 100), (5, 100), (10, 90), (20, 60), (30, 30), (50, 0)]
        for (x, y), (end, value) in itertools.pairwise(anchors):
            if deviation <= end:
                calories = y + (value - y) * (deviation - x) / (end - x)
                break
        protein = min(100, 100 * totals.protein_g / protein_target)
        score = calories * cfg.calorie_weight + protein * cfg.protein_weight
        grade = DailyGrade.C
        for candidate in (DailyGrade.S, DailyGrade.A, DailyGrade.B):
            if candidate == DailyGrade.S and min(calories, protein) < 90:
                continue
            if score >= cfg.thresholds[candidate]:
                grade = candidate
                break
        return GradeResult(grade, score, True, calories, protein)
