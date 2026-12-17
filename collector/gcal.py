"""Read-only Google Calendar REST v3 adapter; strips descriptions, locations, and attendees."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import quote, urlencode

from collector.http import request_form_json, request_json


UTC = timezone.utc
TOKEN_URL = "https://oauth2.googleapis.com/token"
CALENDAR_API_ROOT = "https://www.googleapis.com/calendar/v3/calendars"


def refresh_google_access_token(
    client_id: str,
    client_secret: str,
    refresh_token: str,
    *,
    requester: Callable[..., Any] = request_form_json,
) -> str:
    """Exchange a local OAuth refresh token via POST body; never puts tokens in URLs."""
    if not client_id.strip() or not client_secret.strip() or not refresh_token.strip():
        raise ValueError("Google Calendar client_id, client_secret, and refresh_token are required")
    payload = requester(
        TOKEN_URL,
        {
            "client_id": client_id.strip(),
            "client_secret": client_secret.strip(),
            "refresh_token": refresh_token.strip(),
            "grant_type": "refresh_token",
        },
        headers={},
    )
    access_token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(access_token, str) or not access_token:
        raise RuntimeError("Google OAuth token refresh did not return an access_token")
    return access_token


def normalize_google_calendar_event(
    item: dict[str, Any],
    *,
    range_start: datetime | None = None,
    range_end: datetime | None = None,
) -> dict[str, Any] | None:
    """Keep only event label and timed interval; discard location, description, and people."""
    if item.get("status") == "cancelled":
        return None
    event_id = item.get("id")
    if not isinstance(event_id, str) or not event_id.strip():
        return None
    start_obj = item.get("start")
    end_obj = item.get("end")
    if not isinstance(start_obj, dict) or not isinstance(end_obj, dict):
        return None
    # All-day events carry "date" without "dateTime"; skip them so reminders do not look like 24h classes.
    start_raw = start_obj.get("dateTime")
    end_raw = end_obj.get("dateTime")
    if not isinstance(start_raw, str) or not isinstance(end_raw, str):
        return None

    start_parsed = datetime.fromisoformat(start_raw.replace("Z", "+00:00"))
    end_parsed = datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
    if start_parsed.tzinfo is None or end_parsed.tzinfo is None:
        raise ValueError("Google Calendar dateTime fields must include a timezone")
    start_utc = start_parsed.astimezone(UTC)
    end_utc = end_parsed.astimezone(UTC)
    if start_utc >= end_utc:
        return None
    if range_start is not None and end_utc <= range_start.astimezone(UTC):
        return None
    if range_end is not None and start_utc >= range_end.astimezone(UTC):
        return None

    summary_raw = item.get("summary")
    label = summary_raw.strip() if isinstance(summary_raw, str) and summary_raw.strip() else "Scheduled event"
    timezone_name = start_obj.get("timeZone") if isinstance(start_obj.get("timeZone"), str) else "UTC"
    duration_seconds = int((end_utc - start_utc).total_seconds())
    return {
        "source": "google_calendar",
        "source_record_id": f"gcal:{event_id.strip()}",
        "event_type": "class_session",
        "occurred_at_utc": start_utc.isoformat(),
        "timestamp_precision": "interval",
        "source_timezone": timezone_name,
        "source_method": "api",
        "course_label": label,
        "start_utc": start_utc.isoformat(),
        "end_utc": end_utc.isoformat(),
        "duration_seconds": duration_seconds,
    }


def fetch_google_calendar_events(
    access_token: str,
    start_utc: datetime,
    end_utc: datetime,
    *,
    calendar_id: str = "primary",
    requester: Callable[..., Any] = request_json,
    max_pages: int = 20,
) -> dict[str, Any]:
    """Fetch recurring-expanded timed events using header auth and page-token pagination."""
    if not access_token.strip():
        raise ValueError("Google Calendar access token is required")
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("Google Calendar range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("Google Calendar range start must be before end")

    headers = {"Authorization": f"Bearer {access_token.strip()}"}
    encoded_cal = quote(calendar_id.strip() or "primary", safe="")
    records: dict[str, dict[str, Any]] = {}
    page_token: str | None = None
    pages = 0
    truncated = False

    while pages < max_pages:
        params: dict[str, Any] = {
            "singleEvents": "true",
            "orderBy": "startTime",
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "maxResults": 250,
        }
        if page_token:
            params["pageToken"] = page_token
        url = f"{CALENDAR_API_ROOT}/{encoded_cal}/events?{urlencode(params)}"
        payload = requester(url, headers=headers, timeout=20)
        if not isinstance(payload, dict):
            raise ValueError("Google Calendar API returned an unexpected payload")
        items = payload.get("items", [])
        if not isinstance(items, list):
            raise ValueError("Google Calendar API returned an invalid items field")
        pages += 1
        for item in items:
            if not isinstance(item, dict):
                continue
            normalized = normalize_google_calendar_event(item, range_start=start, range_end=end)
            if normalized is not None:
                records[normalized["source_record_id"]] = normalized
        next_token = payload.get("nextPageToken")
        if isinstance(next_token, str) and next_token:
            page_token = next_token
        else:
            break
    else:
        truncated = True

    status = "partial" if truncated else "complete"
    return {
        "records": sorted(records.values(), key=lambda row: row["start_utc"]),
        "status": status,
        "coverage_start_utc": start.isoformat(),
        "coverage_end_utc": end.isoformat(),
        "detail": f"Fetched {len(records)} timed Google Calendar interval(s) across {pages} page(s).",
    }
