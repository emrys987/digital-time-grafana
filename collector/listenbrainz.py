"""Paginated ListenBrainz listen-history adapter (overcomes Spotify's 50-track window)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
from typing import Any, Callable
from urllib.parse import quote, urlencode

from collector.http import request_json


UTC = timezone.utc
API_ROOT = "https://api.listenbrainz.org/1"
_SPOTIFY_TRACK_RE = re.compile(r"(?:open\.spotify\.com/track/|spotify:track:)([A-Za-z0-9]{16,32})")


def _artist_key(name: str) -> str:
    normalized = " ".join(name.casefold().split())
    return "name:" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _spotify_track_uri(additional_info: dict[str, Any]) -> str | None:
    for field in ("spotify_id", "origin_url"):
        raw = additional_info.get(field)
        if isinstance(raw, str):
            match = _SPOTIFY_TRACK_RE.search(raw)
            if match:
                return f"spotify:track:{match.group(1)}"
    return None


def normalize_listenbrainz_listen(item: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize one ListenBrainz listen without treating track length as listen duration."""
    raw_ts = item.get("listened_at")
    if isinstance(raw_ts, bool) or not isinstance(raw_ts, int) or raw_ts <= 0:
        return None
    metadata = item.get("track_metadata")
    if not isinstance(metadata, dict):
        return None
    artist_name = metadata.get("artist_name")
    track_name = metadata.get("track_name")
    if not (isinstance(artist_name, str) and artist_name.strip() and isinstance(track_name, str) and track_name.strip()):
        return None

    played_at = datetime.fromtimestamp(raw_ts, tz=UTC)
    played_iso = played_at.isoformat()
    additional = metadata.get("additional_info")
    additional = additional if isinstance(additional, dict) else {}

    spotify_uri = _spotify_track_uri(additional)
    recording_mbid = additional.get("recording_mbid")
    track_id = spotify_uri or (f"mbid:{recording_mbid}" if isinstance(recording_mbid, str) and recording_mbid else None)

    if spotify_uri:
        # Matches collector.spotify record IDs so identical Spotify plays deduplicate on upsert.
        identity = f"{spotify_uri}\0{played_iso}"
        record_id = "spotify-play:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
    else:
        identity = f"{track_id or track_name.strip()}\0{artist_name.strip()}\0{played_iso}"
        record_id = "listenbrainz-play:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()

    return {
        "source_record_id": record_id,
        "played_at_utc": played_iso,
        "start_utc": None,
        "end_utc": None,
        "source_timezone": "UTC",
        "source_method": "api",
        "track_id": track_id,
        "track_name": track_name.strip(),
        "artist_key": _artist_key(artist_name),
        "artist_id": None,
        "artist_name": artist_name.strip(),
        "listened_ms": None,
    }


def fetch_listenbrainz_listens(
    username: str,
    start_utc: datetime,
    end_utc: datetime,
    *,
    token: str = "",
    requester: Callable[..., Any] = request_json,
    max_pages: int = 50,
) -> dict[str, Any]:
    """Page backward through ListenBrainz listens in [start_utc, end_utc) using header auth."""
    clean_user = username.strip()
    if not clean_user:
        raise ValueError("ListenBrainz username is required")
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("ListenBrainz range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("ListenBrainz range start must be before end")

    headers: dict[str, str] = {}
    if token.strip():
        if "\n" in token or "\r" in token:
            raise ValueError("ListenBrainz token is invalid")
        headers["Authorization"] = f"Token {token.strip()}"

    min_ts = int(start.timestamp())
    cursor_max_ts = int(end.timestamp())
    if cursor_max_ts <= min_ts:
        cursor_max_ts = min_ts + 1

    records: dict[str, dict[str, Any]] = {}
    pages = 0
    truncated = False
    while pages < max_pages and cursor_max_ts > min_ts:
        params = urlencode({"max_ts": cursor_max_ts, "count": 100})
        url = f"{API_ROOT}/user/{quote(clean_user, safe='')}/listens?{params}"
        payload = requester(url, headers=headers, timeout=20, retry_floor_seconds=1.0)
        body = payload.get("payload", {}) if isinstance(payload, dict) else {}
        listens = body.get("listens", []) if isinstance(body, dict) else []
        if not isinstance(listens, list):
            raise ValueError("ListenBrainz response has an invalid listens list")
        pages += 1
        if not listens:
            break

        oldest_ts: int | None = None
        for item in listens:
            if not isinstance(item, dict):
                continue
            ts = item.get("listened_at")
            if isinstance(ts, int) and not isinstance(ts, bool):
                oldest_ts = ts if oldest_ts is None else min(oldest_ts, ts)
            normalized = normalize_listenbrainz_listen(item)
            if normalized is None:
                continue
            played_at = datetime.fromisoformat(normalized["played_at_utc"])
            if start <= played_at < end:
                records[normalized["source_record_id"]] = normalized

        if oldest_ts is None or oldest_ts <= min_ts or len(listens) < 100:
            break
        if oldest_ts >= cursor_max_ts:
            break
        cursor_max_ts = oldest_ts
    else:
        if pages >= max_pages:
            truncated = True

    status = "partial" if truncated else "complete"
    detail = f"Fetched {len(records)} ListenBrainz play(s) across {pages} page(s)."
    if truncated:
        detail += " Page cap reached; narrow the date range to backfill older history."
    return {
        "records": sorted(records.values(), key=lambda row: row["played_at_utc"]),
        "status": status,
        "coverage_start_utc": start.isoformat(),
        "coverage_end_utc": end.isoformat(),
        "detail": detail,
    }
