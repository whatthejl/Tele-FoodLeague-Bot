from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class FoodEstimate:
    foods: list[dict[str, object]]
    calories: int
    protein_g: float
    carbs_g: float
    fat_g: float
    confidence: str


class FoodVisionService:
    def estimate_food(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> FoodEstimate:
        raise NotImplementedError


class CaptionFoodVisionService(FoodVisionService):
    """Development stub: parse captions like '850 kcal 48p 95c 28f'."""

    def estimate_food(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> FoodEstimate:
        if not caption:
            return FoodEstimate([], 0, 0, 0, 0, "needs_review")
        numbers = [float(token) for token in caption.replace(",", " ").split() if _is_number(token)]
        calories = int(numbers[0]) if numbers else 0
        protein = numbers[1] if len(numbers) > 1 else 0
        carbs = numbers[2] if len(numbers) > 2 else 0
        fat = numbers[3] if len(numbers) > 3 else 0
        return FoodEstimate(
            foods=[{"name": "caption estimate", "source": "manual-caption"}] if calories else [],
            calories=calories,
            protein_g=protein,
            carbs_g=carbs,
            fat_g=fat,
            confidence="manual-caption" if calories else "needs_review",
        )


@dataclass(frozen=True)
class StepEstimate:
    steps: int
    screenshot_date: date | None
    confidence: str
    verification_result: str


class StepScreenshotService:
    def extract_steps(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> StepEstimate:
        raise NotImplementedError


class CaptionStepScreenshotService(StepScreenshotService):
    def extract_steps(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> StepEstimate:
        numbers = [int(float(token)) for token in (caption or "").replace(",", " ").split() if _is_number(token)]
        steps = numbers[0] if numbers else 0
        return StepEstimate(
            steps=steps,
            screenshot_date=None,
            confidence="manual-caption" if steps else "needs_review",
            verification_result="plausible" if steps else "needs_review",
        )


class GymVerificationService:
    def verify(self, media_file_id: str, caption: str | None = None) -> tuple[str, str]:
        return ("plausible", "low")


class GeminiFoodVisionService(FoodVisionService):
    def __init__(self, api_key: str, model: str):
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("Install google-genai to use Gemini vision.") from exc

        self.client = genai.Client(api_key=api_key)
        self.model = model

    def estimate_food(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> FoodEstimate:
        if not image_bytes:
            return CaptionFoodVisionService().estimate_food(image_file_id, caption)
        output = _gemini_structured_image_request(
            client=self.client,
            model=self.model,
            image_bytes=image_bytes,
            mime_type=mime_type,
            prompt=(
                "Estimate the nutrition in this food photo for a fitness tracking bot. "
                "Be conservative and explicit about uncertainty. If the image is not food, "
                "return zero calories and confidence 'low'. Optional user caption: "
                f"{caption or ''}"
            ),
            schema=FOOD_ESTIMATE_SCHEMA,
        )
        return food_estimate_from_payload(output)


class GeminiStepScreenshotService(StepScreenshotService):
    def __init__(self, api_key: str, model: str):
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("Install google-genai to use Gemini vision.") from exc

        self.client = genai.Client(api_key=api_key)
        self.model = model

    def extract_steps(
        self,
        image_file_id: str,
        caption: str | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> StepEstimate:
        if not image_bytes:
            return CaptionStepScreenshotService().extract_steps(image_file_id, caption)
        output = _gemini_structured_image_request(
            client=self.client,
            model=self.model,
            image_bytes=image_bytes,
            mime_type=mime_type,
            prompt=(
                "Read this fitness or health app screenshot. Extract the visible step count "
                "and the relevant date if present. If it is not a plausible step screenshot, "
                "return steps 0 and verification_result 'needs_review'. Optional user caption: "
                f"{caption or ''}"
            ),
            schema=STEP_ESTIMATE_SCHEMA,
        )
        return step_estimate_from_payload(output)


def build_food_vision_service(api_key: str | None, model: str) -> FoodVisionService:
    if api_key:
        return GeminiFoodVisionService(api_key, model)
    return CaptionFoodVisionService()


def build_step_vision_service(api_key: str | None, model: str) -> StepScreenshotService:
    if api_key:
        return GeminiStepScreenshotService(api_key, model)
    return CaptionStepScreenshotService()


FOOD_ESTIMATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "foods": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "portion": {"type": "string"},
                    "calories": {"type": "integer"},
                    "protein_g": {"type": "number"},
                    "carbs_g": {"type": "number"},
                    "fat_g": {"type": "number"},
                },
                "required": ["name", "portion", "calories", "protein_g", "carbs_g", "fat_g"],
            },
        },
        "calories": {"type": "integer"},
        "protein_g": {"type": "number"},
        "carbs_g": {"type": "number"},
        "fat_g": {"type": "number"},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": ["foods", "calories", "protein_g", "carbs_g", "fat_g", "confidence"],
}


STEP_ESTIMATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "steps": {"type": "integer"},
        "screenshot_date": {"type": "string"},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "verification_result": {
            "type": "string",
            "enum": ["plausible", "needs_review", "not_steps"],
        },
    },
    "required": ["steps", "screenshot_date", "confidence", "verification_result"],
}


def _gemini_structured_image_request(
    client: Any,
    model: str,
    image_bytes: bytes,
    mime_type: str,
    prompt: str,
    schema: dict[str, Any],
) -> dict[str, Any]:
    image_data = base64.b64encode(image_bytes).decode("ascii")
    interaction = client.interactions.create(
        model=model,
        input=[
            {"type": "text", "text": prompt},
            {"type": "image", "data": image_data, "mime_type": mime_type},
        ],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": schema,
        },
    )
    return json.loads(interaction.output_text)


def food_estimate_from_payload(payload: dict[str, Any]) -> FoodEstimate:
    return FoodEstimate(
        foods=list(payload.get("foods") or []),
        calories=max(0, int(payload.get("calories") or 0)),
        protein_g=max(0, float(payload.get("protein_g") or 0)),
        carbs_g=max(0, float(payload.get("carbs_g") or 0)),
        fat_g=max(0, float(payload.get("fat_g") or 0)),
        confidence=_normalize_confidence(payload.get("confidence")),
    )


def step_estimate_from_payload(payload: dict[str, Any]) -> StepEstimate:
    raw_date = str(payload.get("screenshot_date") or "").strip()
    parsed_date = None
    if raw_date:
        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError:
            parsed_date = None
    verification = str(payload.get("verification_result") or "needs_review")
    if verification not in {"plausible", "needs_review", "not_steps"}:
        verification = "needs_review"
    return StepEstimate(
        steps=max(0, int(payload.get("steps") or 0)),
        screenshot_date=parsed_date,
        confidence=_normalize_confidence(payload.get("confidence")),
        verification_result=verification,
    )


def _normalize_confidence(value: object) -> str:
    confidence = str(value or "low").strip().lower()
    if confidence not in {"low", "medium", "high", "manual", "manual-caption", "needs_review"}:
        return "low"
    return confidence


def _is_number(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True
