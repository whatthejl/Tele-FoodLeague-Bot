from __future__ import annotations

from datetime import date

from foodleague_bot.services.vision import food_estimate_from_payload, step_estimate_from_payload


def test_food_estimate_payload_is_sanitized() -> None:
    estimate = food_estimate_from_payload(
        {
            "foods": [{"name": "chicken rice", "portion": "1 plate"}],
            "calories": 850,
            "protein_g": 48,
            "carbs_g": 95,
            "fat_g": 28,
            "confidence": "medium",
        }
    )

    assert estimate.calories == 850
    assert estimate.protein_g == 48
    assert estimate.confidence == "medium"


def test_step_estimate_payload_parses_date_and_verification() -> None:
    estimate = step_estimate_from_payload(
        {
            "steps": 12800,
            "screenshot_date": "2026-08-16",
            "confidence": "high",
            "verification_result": "plausible",
        }
    )

    assert estimate.steps == 12800
    assert estimate.screenshot_date == date(2026, 8, 16)
    assert estimate.verification_result == "plausible"
