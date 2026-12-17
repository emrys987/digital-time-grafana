"""Local ActivityWatch (127.0.0.1:5600) bridge; intersects not-afk windows and drops titles."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import quote, urlencode, urlparse

from collector.http import request_json
from collector.mac_screen_watcher import categorize_app
from collector.normalize import normalize_screen_time


UTC = timezone.utc
DEFAULT_AW_URL = "http://127.0.0.1:5600"


def _validate_local_aw_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1", "host.docker.internal"}:
        raise ValueError("ActivityWatch URL must point to a local loopback interface")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("ActivityWatch URL must not include credentials or query strings")
    return cleaned


def _event_bounds(event: dict[str, Any]) -> tuple[datetime, datetime] | None:
    ts_raw = event.get("timestamp")
    dur_raw = event.get("duration")
    if not isinstance(ts_raw, str) or isinstance(dur_raw, bool) or not isinstance(dur_raw, (int, float)):
        return None
    if dur_raw <= 0:
        return None
    start = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
    if start.tzinfo is None:
        return None
    start_utc = start.astimezone(UTC)
    return start_utc, start_utc + timedelta(seconds=float(dur_raw))


def _intersect_active(
    start: datetime, end: datetime, active_spans: list[tuple[datetime, datetime]]
) -> list[tuple[datetime, datetime]]:
    slices: list[tuple[datetime, datetime]] = []
    for active_start, active_end in active_spans:
        if active_end <= start:
            continue
        if active_start >= end:
            break
        lo = max(start, active_start)
        hi = min(end, active_end)
        if lo < hi:
            slices.append((lo, hi))
    return slices


def fetch_activitywatch_screen_time(
    start_utc: datetime,
    end_utc: datetime,
    *,
    base_url: str = DEFAULT_AW_URL,
    operating_system: str = "macOS",
    requester: Callable[..., Any] = request_json,
) -> dict[str, Any]:
    """Read local aw-watcher-window & aw-watcher-afk buckets; strip window titles completely."""
    root = _validate_local_aw_url(base_url or DEFAULT_AW_URL)
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("ActivityWatch range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("ActivityWatch range start must be before end")

    buckets = requester(f"{root}/api/0/buckets/", timeout=10)
    if not isinstance(buckets, dict):
        raise ValueError("ActivityWatch buckets endpoint returned an unexpected payload")

    window_buckets = sorted(bid for bid in buckets if isinstance(bid, str) and bid.startswith("aw-watcher-window_"))
    afk_buckets = sorted(bid for bid in buckets if isinstance(bid, str) and bid.startswith("aw-watcher-afk_"))
    if not window_buckets:
        return {
            "records": [],
            "status": "not_available",
            "coverage_start_utc": None,
            "coverage_end_utc": None,
            "detail": "No aw-watcher-window bucket found in local ActivityWatch server.",
        }

    params = urlencode({"start": start.isoformat(), "end": end.isoformat()})
    active_spans: list[tuple[datetime, datetime]] = []
    for afk_id in afk_buckets:
        afk_events = requester(f"{root}/api/0/buckets/{quote(afk_id, safe='')}/events?{params}", timeout=15)
        if not isinstance(afk_events, list):
            continue
        for item in afk_events:
            if not isinstance(item, dict):
                continue
            data = item.get("data")
            if not isinstance(data, dict) or data.get("status") != "not-afk":
                continue
            bounds = _event_bounds(item)
            if bounds:
                active_spans.append((max(start, bounds[0]), min(end, bounds[1])))
    active_spans.sort(key=lambda pair: pair[0])

    records_by_id: dict[str, dict[str, Any]] = {}
    observed_bounds: list[datetime] = []
    for win_id in window_buckets:
        win_events = requester(f"{root}/api/0/buckets/{quote(win_id, safe='')}/events?{params}", timeout=15)
        if not isinstance(win_events, list):
            continue
        for item in win_events:
            if not isinstance(item, dict):
                continue
            data = item.get("data")
            if not isinstance(data, dict):
                continue
            # Only `app` is extracted; `title` / `url` are intentionally ignored.
            app_name = data.get("app")
            if not isinstance(app_name, str) or not app_name.strip():
                continue
            bounds = _event_bounds(item)
            if not bounds:
                continue
            clipped_start = max(start, bounds[0])
            clipped_end = min(end, bounds[1])
            if clipped_start >= clipped_end:
                continue
            spans = _intersect_active(clipped_start, clipped_end, active_spans) if afk_buckets else [(clipped_start, clipped_end)]
            for span_start, span_end in spans:
                seconds = int(round((span_end - span_start).total_seconds()))
                if seconds <= 0:
                    continue
                normalized = normalize_screen_time(
                    {
                        "date": span_start.date().isoformat(),
                        "application": app_name.strip(),
                        "category": categorize_app(app_name),
                        "operating_system": operating_system,
                        "start": span_start.isoformat(),
                        "end": span_end.isoformat(),
                        "duration_seconds": seconds,
                    },
                    "local_log",
                )
                records_by_id[normalized["source_record_id"]] = normalized
                observed_bounds.extend((span_start, span_end))

    records = sorted(records_by_id.values(), key=lambda row: row["start_utc"])
    cov_start = min(observed_bounds).isoformat() if observed_bounds else None
    cov_end = max(observed_bounds).isoformat() if observed_bounds else None
    if cov_start and cov_end and cov_start == cov_end:
        cov_start = cov_end = None
    return {
        "records": records,
        "status": "partial" if cov_start and cov_end else "pending",
        "coverage_start_utc": cov_start,
        "coverage_end_utc": cov_end,
        "detail": f"Imported {len(records)} active foreground app interval(s) from local ActivityWatch without window titles.",
    }
