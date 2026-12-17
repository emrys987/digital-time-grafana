"""Allow-listed normalizers for screen-time imports."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
import hashlib
import json
import re
from typing import Any
from zoneinfo import ZoneInfo


UTC = timezone.utc
ISTANBUL = ZoneInfo("Europe/Istanbul")
_SOURCE_METHODS = {"api", "export", "manual", "local_log"}


def _parse_time(value: str, *, is_day: bool = False) -> tuple[datetime, str]:
    if is_day:
        parsed_day = date.fromisoformat(value)
        return datetime.combine(parsed_day, time.min, ISTANBUL).astimezone(UTC), "day"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone; use date for day-only data")
    precision = "second" if parsed.second or parsed.microsecond else "minute"
    return parsed.astimezone(UTC), precision


def _source_timezone(value: str, *, is_day: bool = False) -> str:
    if is_day:
        return "Europe/Istanbul"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone; use date for day-only data")
    return parsed.tzname() or "UTC"


def _source_method(value: str) -> str:
    if value not in _SOURCE_METHODS:
        raise ValueError(f"source_method must be one of {sorted(_SOURCE_METHODS)}")
    return value


def _stable_id(prefix: str, explicit_id: Any, fields: dict[str, Any]) -> str:
    if explicit_id:
        return f"{prefix}:{explicit_id}"
    payload = json.dumps(fields, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"


def normalize_screen_time(record: dict[str, Any], source_method: str) -> dict[str, Any]:
    """Normalize app usage; day totals stay day-level if boundaries are unavailable."""
    method = _source_method(source_method)
    if not record.get("date") or not record.get("application"):
        raise ValueError("Screen-time row requires date and application")
    occurred, precision = _parse_time(str(record["date"]), is_day=True)
    start_utc = end_utc = None
    if record.get("start") and record.get("end"):
        start, _ = _parse_time(str(record["start"]))
        end, _ = _parse_time(str(record["end"]))
        if start >= end:
            raise ValueError("Screen-time start must be earlier than end")
        start_utc, end_utc = start.isoformat(), end.isoformat()
        precision = "interval"

    duration = record.get("duration_seconds")
    if duration not in (None, ""):
        if isinstance(duration, bool) or int(duration) != float(duration) or int(duration) < 0:
            raise ValueError("duration_seconds must be a non-negative integer or null")
        duration = int(duration)
    else:
        duration = None

    identity_fields = {
        "date": str(record["date"]),
        "application": str(record["application"]),
        "operating_system": record.get("operating_system"),
        "duration_seconds": duration,
        "start_utc": start_utc,
        "end_utc": end_utc,
    }
    return {
        "source": "screen_time",
        "source_record_id": _stable_id("screen", record.get("id"), identity_fields),
        "event_type": "app_usage",
        "occurred_at_utc": occurred.isoformat(),
        "timestamp_precision": precision,
        "source_timezone": "Europe/Istanbul",
        "application_name": str(record["application"]),
        "app_category": record.get("category") or "uncategorized",
        "operating_system": record.get("operating_system") or None,
        "start_utc": start_utc,
        "end_utc": end_utc,
        "duration_seconds": duration,
        "source_method": method,
    }
