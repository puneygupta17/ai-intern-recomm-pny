"""'Today' in the app's time zone (design §9.5). A dependency, so tests can fix the date."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def today() -> date:
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()
