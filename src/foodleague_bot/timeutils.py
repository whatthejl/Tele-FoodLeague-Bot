from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def utc_now() -> datetime:
    return datetime.now(UTC)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Timezone-aware datetime required.")
    return value.astimezone(UTC)


def local_date_from_utc(value: datetime, timezone: ZoneInfo) -> date:
    return ensure_utc(value).astimezone(timezone).date()


def parse_local_date(value: str) -> date:
    return date.fromisoformat(value)
