"""Privacy-minimizing normalization for GitHub user event payloads."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

from collector.http import request_json

_EVENT_TYPES = {
    "PushEvent": ("commit_push", "commit"),
    "PullRequestEvent": ("pull_request", "event"),
    "IssuesEvent": ("issue", "event"),
    "PullRequestReviewEvent": ("code_review", "event"),
    "PullRequestReviewCommentEvent": ("code_review_comment", "event"),
}


def normalize_github_event(event: dict[str, Any]) -> dict[str, Any] | None:
    """Return allow-listed activity fields; discard titles, messages and bodies."""
    event_type = event.get("type")
    mapping = _EVENT_TYPES.get(event_type)
    if mapping is None:
        return None

    event_id = event.get("id")
    timestamp = event.get("created_at")
    repository = event.get("repo", {}).get("name")
    if not event_id or not timestamp or not repository:
        raise ValueError("GitHub event is missing its id, timestamp, or repository")
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("GitHub event timestamp must include a timezone")

    normalized_type, unit = mapping
    payload = event.get("payload") or {}
    quantity = payload.get("size") if event_type == "PushEvent" else 1
    if quantity is not None and (isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0):
        raise ValueError("GitHub push size must be a non-negative integer")
    return {
        "source": "github",
        "source_record_id": f"github:{event_id}",
        "event_type": normalized_type,
        "occurred_at_utc": parsed.astimezone(timezone.utc).isoformat(),
        "source_timezone": "UTC",
        "repository": repository,
        "quantity": quantity,
        "unit": unit,
    }


def fetch_github_events(
    username: str,
    token: str,
    start_utc: datetime,
    end_utc: datetime,
    *,
    now: datetime | None = None,
    opener: Any = None,
    sleep: Any = None,
) -> dict[str, Any]:
    """Fetch supported user activity and report GitHub Events API coverage limits."""
    if not token:
        raise ValueError("GitHub token is required")
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("GitHub range must use timezone-aware datetimes")
    start_utc = start_utc.astimezone(timezone.utc)
    end_utc = end_utc.astimezone(timezone.utc)
    if start_utc >= end_utc:
        raise ValueError("GitHub range start must be before end")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    window_start = now - timedelta(days=30)
    coverage_start = max(start_utc, window_start)
    coverage_end = min(end_utc, now)
    has_coverage = coverage_start < coverage_end
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    records: list[dict[str, Any]] = []
    truncated = False
    earliest = None
    if has_coverage:
        for page in range(1, 4):
            url = f"https://api.github.com/users/{quote(username, safe='')}/events?per_page=100&page={page}"
            optional = {}
            if opener is not None:
                optional["opener"] = opener
            if sleep is not None:
                optional["sleep"] = sleep
            events = request_json(url, headers=headers, timeout=15, **optional)
            if not isinstance(events, list):
                raise ValueError("GitHub Events API returned an unexpected response")
            timestamps = []
            for event in events:
                created = event.get("created_at")
                if not created:
                    continue
                timestamp = datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(timezone.utc)
                timestamps.append(timestamp)
                if coverage_start <= timestamp < coverage_end:
                    normalized = normalize_github_event(event)
                    if normalized is not None:
                        records.append(normalized)
            if timestamps:
                page_earliest = min(timestamps)
                earliest = page_earliest if earliest is None else min(earliest, page_earliest)
            if len(events) < 100 or (timestamps and min(timestamps) <= coverage_start):
                break
            if page == 3:
                truncated = True

    reasons = []
    if start_utc < window_start:
        reasons.append("requested start precedes the Events API 30-day window")
    if end_utc > now:
        reasons.append("requested end is in the future; the Events API has no future coverage")
    if not has_coverage:
        reasons.append("requested range does not overlap the available Events API window")
    if truncated:
        reasons.append("the Events API page limit may omit older activity")
    return {
        "records": records,
        "status": "not_available" if not has_coverage else "partial" if reasons else "complete",
        "requested_start_utc": start_utc.isoformat(),
        "requested_end_utc": end_utc.isoformat(),
        "coverage_start_utc": coverage_start.isoformat() if has_coverage else None,
        "coverage_end_utc": coverage_end.isoformat() if has_coverage else None,
        "earliest_event_utc": earliest.isoformat() if earliest else None,
        "fetched_at_utc": now.isoformat(),
        "detail": "; ".join(reasons) if reasons else None,
    }


_CONTRIBUTION_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_github_contribution_calendar(
    username: str,
    token: str,
    *,
    now: datetime | None = None,
    days: int = 365,
    opener: Any = None,
    sleep: Any = None,
) -> dict[str, Any]:
    """Fetch 365-day daily GitHub contribution counts via GraphQL (date + count only)."""
    clean_user = username.strip()
    if not clean_user or not token.strip():
        raise ValueError("GitHub username and token are required")
    end_dt = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(microsecond=0)
    # GitHub GraphQL contributionsCollection allows at most a 1-year span per query.
    bounded_days = max(7, min(int(days), 365))
    start_dt = (end_dt - timedelta(days=bounded_days)).replace(hour=0, minute=0, second=0)

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token.strip()}",
    }
    optional: dict[str, Any] = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep

    payload = request_json(
        "https://api.github.com/graphql",
        method="POST",
        headers=headers,
        body={
            "query": _CONTRIBUTION_QUERY,
            "variables": {
                "login": clean_user,
                "from": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        },
        timeout=20,
        **optional,
    )
    if not isinstance(payload, dict) or payload.get("errors"):
        raise RuntimeError("GitHub GraphQL contributionCalendar query returned an error")
    calendar = (
        (payload.get("data") or {})
        .get("user", {})
        .get("contributionsCollection", {})
        .get("contributionCalendar")
    )
    if not isinstance(calendar, dict) or not isinstance(calendar.get("weeks"), list):
        raise ValueError("GitHub GraphQL response is missing contributionCalendar weeks")

    records: list[dict[str, Any]] = []
    for week in calendar["weeks"]:
        if not isinstance(week, dict):
            continue
        for day_item in week.get("contributionDays") or []:
            if not isinstance(day_item, dict):
                continue
            day_str = day_item.get("date")
            count = day_item.get("contributionCount")
            if not isinstance(day_str, str) or isinstance(count, bool) or not isinstance(count, int) or count < 0:
                continue
            # Store all days (including 0) as day-precision calendar rows so the 52-week heatmap has full coverage.
            day_utc = datetime.fromisoformat(f"{day_str}T00:00:00+00:00")
            records.append(
                {
                    "source": "github",
                    "source_record_id": f"github:calendar:{clean_user.lower()}:{day_str}",
                    "event_type": "daily_contribution",
                    "occurred_at_utc": day_utc.isoformat(),
                    "timestamp_precision": "day",
                    "source_timezone": "UTC",
                    "source_method": "api",
                    "quantity": count,
                    "unit": "contribution",
                }
            )
    return {
        "records": records,
        "total_contributions": calendar.get("totalContributions", sum(r["quantity"] for r in records)),
        "coverage_start_utc": start_dt.isoformat(),
        "coverage_end_utc": end_dt.isoformat(),
    }
