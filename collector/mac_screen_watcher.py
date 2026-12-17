"""macOS foreground app & hardware idle tracker (captures app names only, never window titles)."""

from __future__ import annotations

from datetime import datetime, timezone
import re
import subprocess
import time
from typing import Any, Callable

from collector.http import request_json


UTC = timezone.utc
_HID_IDLE_RE = re.compile(r'"HIDIdleTime"\s*=\s*(\d+)')
_LSAPPINFO_NAME_RE = re.compile(r'"LSDisplayName"\s*=\s*"([^"]+)"')

_CATEGORY_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "development",
        (
            "code",
            "visual studio code",
            "cursor",
            "antigravity",
            "zed",
            "xcode",
            "pycharm",
            "intellij",
            "webstorm",
            "goland",
            "clion",
            "terminal",
            "iterm",
            "warp",
            "alacritty",
            "kitty",
            "ghostty",
            "docker",
            "postman",
            "tableplus",
            "dbeaver",
        ),
    ),
    (
        "education",
        (
            "preview",
            "books",
            "zotero",
            "anki",
            "obsidian",
            "PDF",
            "skim",
            "goodnotes",
            "notability",
            "jupyter",
            "matlab",
            "rstudio",
        ),
    ),
    (
        "communication",
        (
            "slack",
            "discord",
            "whatsapp",
            "telegram",
            "messages",
            "mail",
            "outlook",
            "thunderbird",
            "zoom",
            "microsoft teams",
            "facetime",
        ),
    ),
    (
        "entertainment",
        (
            "spotify",
            "music",
            "vlc",
            "iina",
            "tv",
            "podcasts",
            "steam",
        ),
    ),
    (
        "productivity",
        (
            "notes",
            "calendar",
            "reminders",
            "notion",
            "linear",
            "things",
            "todoist",
            "pages",
            "numbers",
            "keynote",
            "microsoft word",
            "microsoft excel",
            "microsoft powerpoint",
        ),
    ),
    (
        "utilities",
        (
            "finder",
            "system settings",
            "system preferences",
            "activity monitor",
            "1password",
            "passwords",
            "raycast",
            "alfred",
        ),
    ),
)


def categorize_app(app_name: str) -> str:
    lowered = app_name.strip().casefold()
    for category, keywords in _CATEGORY_RULES:
        if any(keyword.casefold() in lowered for keyword in keywords):
            return category
    return "uncategorized"


def parse_ioreg_idle_seconds(ioreg_output: str) -> float | None:
    """Extract hardware input idle time in seconds from `ioreg -c IOHIDSystem -d 4`."""
    match = _HID_IDLE_RE.search(ioreg_output)
    if not match:
        return None
    return int(match.group(1)) / 1_000_000_000.0


def parse_lsappinfo_name(lsappinfo_output: str) -> str | None:
    """Extract LSDisplayName without reading any window or document metadata."""
    match = _LSAPPINFO_NAME_RE.search(lsappinfo_output)
    if not match:
        return None
    name = match.group(1).strip()
    return name or None


def read_macos_idle_seconds(runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run) -> float | None:
    completed = runner(
        ["/usr/sbin/ioreg", "-c", "IOHIDSystem", "-d", "4"],
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return parse_ioreg_idle_seconds(completed.stdout)


def read_macos_frontmost_app(runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run) -> str | None:
    """Read only the frontmost bundle display name via /usr/bin/lsappinfo."""
    front = runner(["/usr/bin/lsappinfo", "front"], capture_output=True, text=True, timeout=3, check=False)
    asn = front.stdout.strip()
    if front.returncode != 0 or not asn or asn == "NULL":
        return None
    info = runner(
        ["/usr/bin/lsappinfo", "info", "-only", "name", asn],
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if info.returncode != 0:
        return None
    return parse_lsappinfo_name(info.stdout)


class ForegroundSessionAggregator:
    """Coalesces periodic foreground app samples into non-overlapping active intervals."""

    def __init__(self, *, idle_threshold_seconds: float = 180.0, max_gap_seconds: float = 45.0) -> None:
        if idle_threshold_seconds <= 0 or max_gap_seconds <= 0:
            raise ValueError("Thresholds must be positive")
        self.idle_threshold_seconds = idle_threshold_seconds
        self.max_gap_seconds = max_gap_seconds
        self._current_app: str | None = None
        self._segment_start: datetime | None = None
        self._last_seen: datetime | None = None
        self.first_sample_utc: datetime | None = None
        self.last_sample_utc: datetime | None = None
        self._completed: list[dict[str, Any]] = []

    def observe(self, observed_at: datetime, app_name: str | None, idle_seconds: float | None) -> None:
        if observed_at.tzinfo is None:
            raise ValueError("observed_at must be timezone-aware")
        ts = observed_at.astimezone(UTC)
        if self.first_sample_utc is None or ts < self.first_sample_utc:
            self.first_sample_utc = ts
        if self.last_sample_utc is None or ts > self.last_sample_utc:
            self.last_sample_utc = ts

        is_idle = idle_seconds is not None and idle_seconds >= self.idle_threshold_seconds
        clean_app = app_name.strip() if isinstance(app_name, str) and app_name.strip() else None

        if self._current_app is not None and self._last_seen is not None:
            gap = (ts - self._last_seen).total_seconds()
            if gap < 0:
                return
            if gap > self.max_gap_seconds:
                # Machine slept or sampling paused: close at last known active sample, never across the gap.
                self._close_current(self._last_seen)
            elif is_idle or clean_app != self._current_app:
                self._close_current(ts)

        if not is_idle and clean_app is not None:
            if self._current_app is None:
                self._current_app = clean_app
                self._segment_start = ts
            self._last_seen = ts

    def _close_current(self, end_at: datetime) -> None:
        if self._current_app and self._segment_start and end_at > self._segment_start:
            self._completed.append(
                {
                    "application": self._current_app,
                    "category": categorize_app(self._current_app),
                    "operating_system": "macOS",
                    "start": self._segment_start.isoformat(),
                    "end": end_at.isoformat(),
                }
            )
        self._current_app = None
        self._segment_start = None
        self._last_seen = None

    def drain(self, *, close_at: datetime | None = None) -> list[dict[str, Any]]:
        if close_at is not None:
            self._close_current(close_at.astimezone(UTC))
        items = list(self._completed)
        self._completed.clear()
        return items


def push_screen_time_batch(
    intervals: list[dict[str, Any]],
    *,
    ingest_url: str,
    ingest_token: str,
    coverage_start_utc: datetime | None = None,
    coverage_end_utc: datetime | None = None,
    requester: Callable[..., Any] = request_json,
) -> dict[str, Any]:
    if not ingest_token.strip():
        raise ValueError("LOCAL_INGEST_TOKEN is required to push screen-time intervals")
    if not intervals:
        return {"stored": 0}
    body: dict[str, Any] = {"intervals": intervals}
    if coverage_start_utc and coverage_end_utc and coverage_start_utc < coverage_end_utc:
        body["coverage_start_utc"] = coverage_start_utc.astimezone(UTC).isoformat()
        body["coverage_end_utc"] = coverage_end_utc.astimezone(UTC).isoformat()
    return requester(
        ingest_url.rstrip("/") + "/v1/screen-time",
        method="POST",
        headers={"Authorization": f"Bearer {ingest_token.strip()}"},
        body=body,
        timeout=10,
    )


def run_macos_watcher(
    *,
    ingest_url: str = "http://127.0.0.1:8092",
    ingest_token: str,
    poll_seconds: float = 5.0,
    flush_seconds: float = 60.0,
    idle_threshold_seconds: float = 180.0,
    duration_limit_seconds: float | None = None,
) -> int:
    """Sample frontmost macOS application names and flush active intervals to local ingest-api."""
    aggregator = ForegroundSessionAggregator(
        idle_threshold_seconds=idle_threshold_seconds,
        max_gap_seconds=max(poll_seconds * 4.0, 30.0),
    )
    started_monotonic = time.monotonic()
    last_flush = started_monotonic
    total_pushed = 0
    try:
        while True:
            now_utc = datetime.now(UTC)
            aggregator.observe(now_utc, read_macos_frontmost_app(), read_macos_idle_seconds())
            elapsed = time.monotonic() - started_monotonic
            if time.monotonic() - last_flush >= flush_seconds:
                batch = aggregator.drain(close_at=now_utc)
                if batch:
                    result = push_screen_time_batch(
                        batch,
                        ingest_url=ingest_url,
                        ingest_token=ingest_token,
                        coverage_start_utc=aggregator.first_sample_utc,
                        coverage_end_utc=now_utc,
                    )
                    total_pushed += int(result.get("stored", len(batch)))
                last_flush = time.monotonic()
            if duration_limit_seconds is not None and elapsed >= duration_limit_seconds:
                break
            time.sleep(poll_seconds)
    except KeyboardInterrupt:
        pass
    final_now = datetime.now(UTC)
    remaining = aggregator.drain(close_at=final_now)
    if remaining:
        result = push_screen_time_batch(
            remaining,
            ingest_url=ingest_url,
            ingest_token=ingest_token,
            coverage_start_utc=aggregator.first_sample_utc,
            coverage_end_utc=final_now,
        )
        total_pushed += int(result.get("stored", len(remaining)))
    return total_pushed
