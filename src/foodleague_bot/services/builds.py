from __future__ import annotations

from dataclasses import dataclass

from foodleague_bot.config import FitnessClass, GameConfig
from foodleague_bot.db.repositories import BuildInput

ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


@dataclass(frozen=True)
class BuildCalculator:
    config: GameConfig
    bmr_formula_version: str = "mifflin-st-jeor-v1"
    protein_formula_version: str = "class-adjusted-weight-v1"

    def calculate(
        self,
        fitness_class: FitnessClass,
        calorie_modifier: float | None,
        age: int,
        sex: str,
        height_cm: float,
        weight_kg: float,
        activity_level: str,
    ) -> BuildInput:
        class_config = self.config.classes[fitness_class]
        modifier = class_config.default_modifier if calorie_modifier is None else calorie_modifier
        if not (
            -1 < modifier < 10 and 0 < age <= 125 and 0 < height_cm <= 300 and 0 < weight_kg <= 700
        ):
            raise ValueError("Check your age, height, weight and modifier.")
        normalized_sex = sex.strip().lower()
        if normalized_sex not in {"male", "female"}:
            raise ValueError("Sex must be 'male' or 'female' for Mifflin-St Jeor.")
        normalized_activity = activity_level.strip().lower()
        if normalized_activity not in ACTIVITY_FACTORS:
            choices = ", ".join(ACTIVITY_FACTORS)
            raise ValueError(f"Unknown activity level. Choose one of: {choices}.")

        bmr = self._mifflin_st_jeor(
            sex=normalized_sex, age=age, height_cm=height_cm, weight_kg=weight_kg
        )
        maintenance = bmr * ACTIVITY_FACTORS[normalized_activity]
        calorie_target = round(maintenance * (1 + modifier))
        protein_target = self._protein_target(fitness_class, weight_kg)

        if min(calorie_target, protein_target) <= 0:
            raise ValueError("Check your measurements.")
        return BuildInput(
            fitness_class=fitness_class,
            calorie_modifier=modifier,
            age=age,
            sex=normalized_sex,
            height_cm=height_cm,
            weight_kg=weight_kg,
            activity_level=normalized_activity,
            bmr=bmr,
            maintenance_calories=maintenance,
            calorie_target=calorie_target,
            protein_target=protein_target,
            build_formula_version=self.bmr_formula_version,
            protein_formula_version=self.protein_formula_version,
        )

    @staticmethod
    def _mifflin_st_jeor(sex: str, age: int, height_cm: float, weight_kg: float) -> float:
        base = (10 * weight_kg) + (6.25 * height_cm) - (5 * age)
        if sex == "male":
            return base + 5
        return base - 161

    @staticmethod
    def _protein_target(fitness_class: FitnessClass, weight_kg: float) -> int:
        capped_weight = min(weight_kg, 110)
        multiplier = {
            FitnessClass.ASSASSIN: 2.0,
            FitnessClass.FIGHTER: 1.8,
            FitnessClass.TANK: 1.7,
        }[fitness_class]
        return round(capped_weight * multiplier)
