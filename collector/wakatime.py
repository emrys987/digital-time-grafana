"""Read-only WakaTime / Wakapi coding-duration adapter (no file paths stored)."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Any
from urllib.parse import urlencode, urlparse
from zoneinfo import ZoneInfo

from collector.http import request_json


UTC = timezone.utc
ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_BASE_URL = "https://wakatime.com/api/v1"


def _validate_base_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("WakaTime API URL must not embed credentials or query parameters")
    if parsed.scheme == "https" and parsed.hostname:
        return cleaned
    if parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}:
        return cleaned
    raise ValueError("WakaTime API URL must use HTTPS (or loopback HTTP for local Wakapi)")


def _basic_auth_header(api_key: str) -> dict[str, str]:
    token = api_key.strip()
    if not token or "\n" in token or "\r" in token:
        raise ValueError("WakaTime API key is required")
    encoded = base64.b64encode(token.encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {encoded}"}


def normalize_wakatime_duration(
    item: dict[str, Any],
    *,
    clip_start: datetime | None = None,
    clip_end: datetime | None = None,
) -> dict[str, Any] | None:
    """Map one duration slice to an allow-listed coding interval; discard entities/files."""
    raw_time = item.get("time")
    raw_duration = item.get("duration")
    if isinstance(raw_time, bool) or not isinstance(raw_time, (int, float)):
        raise ValueError("WakaTime duration row is missing numeric start time")
    if isinstance(raw_duration, bool) or not isinstance(raw_duration, (int, float)):
        raise ValueError("WakaTime duration row is missing numeric duration")
    if raw_duration <= 0:
        return None

    start = datetime.fromtimestamp(float(raw_time), tz=UTC)
    end = start + timedelta(seconds=float(raw_duration))
    if clip_start is not None:
        start = max(start, clip_start.astimezone(UTC))
    if clip_end is not None:
        end = min(end, clip_end.astimezone(UTC))
    seconds = int(round((end - start).total_seconds()))
    if seconds <= 0 or start >= end:
        return None

    editor_raw = item.get("editor")
    editor = editor_raw.strip() if isinstance(editor_raw, str) and editor_raw.strip() else "IDE"
    identity = f"{start.isoformat()}\0{end.isoformat()}\0{editor}"
    record_id = "wakatime:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return {
        "source": "wakatime",
        "source_record_id": record_id,
        "event_type": "coding_interval",
        "occurred_at_utc": start.isoformat(),
        "timestamp_precision": "interval",
        "source_timezone": "UTC",
        "source_method": "api",
        "application_name": editor,
        "app_category": "development",
        "start_utc": start.isoformat(),
        "end_utc": end.isoformat(),
        "duration_seconds": seconds,
    }


def fetch_wakatime_durations(
    api_key: str,
    start_utc: datetime,
    end_utc: datetime,
    *,
    base_url: str = DEFAULT_BASE_URL,
    opener: Any = None,
    sleep: Any = None,
) -> dict[str, Any]:
    """Fetch day-by-day editor durations across [start_utc, end_utc) without file paths."""
    headers = _basic_auth_header(api_key)
    root = _validate_base_url(base_url or DEFAULT_BASE_URL)
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("WakaTime range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("WakaTime range start must be before end")

    optional: dict[str, Any] = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep

    current_day = start.astimezone(ISTANBUL).date()
    last_day = (end - timedelta(microseconds=1)).astimezone(ISTANBUL).date()
    records_by_id: dict[str, dict[str, Any]] = {}
    days_queried = 0
    while current_day <= last_day:
        query = urlencode(
            {
                "date": current_day.isoformat(),
                "slice_by": "editor",
                "timezone": "Europe/Istanbul",
            }
        )
        payload = request_json(f"{root}/users/current/durations?{query}", headers=headers, timeout=20, **optional)
        rows = payload.get("data", []) if isinstance(payload, dict) else []
        if not isinstance(rows, list):
            raise ValueError("WakaTime durations response has an unexpected data field")
        for item in rows:
            if not isinstance(item, dict):
                continue
            normalized = normalize_wakatime_duration(item, clip_start=start, clip_end=end)
            if normalized is not None:
                records_by_id[normalized["source_record_id"]] = normalized
        days_queried += 1
        current_day += timedelta(days=1)

    records = sorted(records_by_id.values(), key=lambda row: row["start_utc"])
    return {
        "records": records,
        "status": "complete",
        "coverage_start_utc": start.isoformat(),
        "coverage_end_utc": end.isoformat(),
        "detail": f"Fetched {len(records)} allow-listed IDE coding interval(s) across {days_queried} Europe/Istanbul day(s).",
    }
