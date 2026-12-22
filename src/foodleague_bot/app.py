from __future__ import annotations

import logging
import os
from pathlib import Path

from foodleague_bot.config import GameConfig, RuntimeSettings
from foodleague_bot.db.database import Database
from foodleague_bot.services.game import FoodLeagueService


def load_dotenv(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


def build_service(settings: RuntimeSettings) -> FoodLeagueService:
    database = Database(settings.sqlite_path)
    database.initialize()
    return FoodLeagueService(
        database=database,
        game_config=GameConfig(),
        community_timezone=settings.community_timezone,
    )


def main() -> None:
    load_dotenv()
    settings = RuntimeSettings.from_env()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not settings.telegram_bot_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is required to run the Telegram bot.")
    service = build_service(settings)
    from foodleague_bot.services.vision import build_food_vision_service, build_step_vision_service
    from foodleague_bot.telegram.bot import run_bot

    run_bot(
        service,
        settings.telegram_bot_token,
        food_vision=build_food_vision_service(settings.gemini_api_key, settings.gemini_model),
        step_vision=build_step_vision_service(settings.gemini_api_key, settings.gemini_model),
        admins=settings.admin_telegram_ids,
        players=frozenset(
            int(value) for value in os.getenv("PLAYER_TELEGRAM_IDS", "").split(",") if value.strip()
        ),
    )


if __name__ == "__main__":
    main()
