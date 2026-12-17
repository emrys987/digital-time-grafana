"""Read-only Spotify Web API adapter for the user's recent listening history."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from typing import Any, Callable
from urllib.parse import urlencode

from collector.http import request_form_json, request_json


UTC = timezone.utc
RECENTLY_PLAYED_URL = "https://api.spotify.com/v1/me/player/recently-played"


def _iso_utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _artist_key(name: str) -> str:
    normalized = " ".join(name.casefold().split())
    return "name:" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_recently_played_item(item: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a recent-play item without treating track length as listen time."""
    track = item.get("track")
    if not isinstance(track, dict):
        return None
    artists = track.get("artists") or []
    artist = artists[0] if artists and isinstance(artists[0], dict) else {}
    artist_name = artist.get("name")
    track_name = track.get("name")
    played_at_raw = item.get("played_at")
    if not (isinstance(artist_name, str) and artist_name.strip()
            and isinstance(track_name, str) and track_name.strip()
            and isinstance(played_at_raw, str)):
        return None
    try:
        played_at = datetime.fromisoformat(played_at_raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Spotify recent history contains an invalid timestamp") from exc
    if played_at.tzinfo is None:
        raise ValueError("Spotify recent history timestamps must include a timezone")
    played_at = played_at.astimezone(UTC)
    track_uri = track.get("uri")
    track_id = track_uri if isinstance(track_uri, str) else None
    if not track_id and isinstance(track.get("id"), str):
        track_id = "spotify:track:" + track["id"]
    identity = f"{track_id or track_name}\0{_iso_utc(played_at)}"
    record_id = "spotify-play:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
    raw_duration = track.get("duration_ms")
    track_duration_ms = (
        int(raw_duration)
        if not isinstance(raw_duration, bool) and isinstance(raw_duration, int) and raw_duration > 0
        else None
    )
    return {
        "source_record_id": record_id,
        "played_at_utc": _iso_utc(played_at),
        "start_utc": None,
        "end_utc": None,
        "source_timezone": "UTC",
        "source_method": "api",
        "track_id": track_id,
        "track_name": track_name.strip(),
        "artist_key": _artist_key(artist_name),
        "artist_id": artist.get("id") if isinstance(artist.get("id"), str) else None,
        "artist_name": artist_name.strip(),
        "listened_ms": None,
        "track_duration_ms": track_duration_ms,
    }


def fetch_recently_played(
    access_token: str,
    after: datetime | None,
    *,
    requester: Callable[..., Any] = request_json,
    max_pages: int = 100,
) -> dict[str, Any]:
    """Fetch a cursor window, paging backward when Spotify's 50-item page fills."""
    if not access_token:
        raise ValueError("Spotify access token is required")
    if after is not None and after.tzinfo is None:
        raise ValueError("Spotify cursor must be timezone-aware")

    headers = {"Authorization": f"Bearer {access_token}"}
    cursor = after.astimezone(UTC) if after else None
    records: dict[str, dict[str, Any]] = {}
    first_seen: datetime | None = None
    page_count = 0
    complete = False
    while page_count < max_pages:
        params = {"limit": 50}
        if page_count == 0 and cursor:
            params["after"] = int(cursor.timestamp() * 1000)
        elif page_count > 0:
            params["before"] = int(oldest_seen.timestamp() * 1000)
        url = RECENTLY_PLAYED_URL + "?" + urlencode(params)
        payload = requester(url, headers=headers)
        items = payload.get("items", []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            raise ValueError("Spotify recent history response has invalid items")
        page_count += 1

        parsed_page = []
        for item in items:
            if not isinstance(item, dict):
                continue
            normalized = normalize_recently_played_item(item)
            if normalized is not None:
                played_at = datetime.fromisoformat(normalized["played_at_utc"])
                parsed_page.append((played_at, normalized))
                first_seen = min(first_seen, played_at) if first_seen else played_at
                if cursor is None or played_at > cursor:
                    records[normalized["source_record_id"]] = normalized

        if len(items) < 50:
            complete = cursor is not None
            break
        if cursor is None:
            # Do not turn the first-run API window into an attempted history backfill.
            break
        if not parsed_page:
            break
        new_oldest = min(value for value, _ in parsed_page)
        if cursor is not None and new_oldest <= cursor:
            complete = True
            break
        if page_count > 1 and new_oldest >= oldest_seen:
            break
        oldest_seen = new_oldest
    status = "complete" if complete else "partial"
    end = datetime.now(UTC)
    return {
        "records": sorted(records.values(), key=lambda row: row["played_at_utc"]),
        "status": status,
        "coverage_start_utc": _iso_utc(cursor or first_seen) if (cursor or first_seen) else None,
        "coverage_end_utc": _iso_utc(end),
        "detail": f"Fetched {len(records)} recent Spotify plays across {page_count} page(s).",
    }


def refresh_access_token(
    client_id: str,
    refresh_token: str,
    *,
    env_file: str | None = None,
    requester: Callable[..., Any] = request_form_json,
) -> str:
    """Exchange a refresh token without logging credentials or response data."""
    if not client_id or not refresh_token:
        raise ValueError("Spotify client ID and refresh token are required")
    payload = requester(
        "https://accounts.spotify.com/api/token",
        {"grant_type": "refresh_token", "refresh_token": refresh_token, "client_id": client_id},
        headers={},
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("access_token"), str):
        raise RuntimeError("Spotify token refresh did not return an access token")
    rotated = payload.get("refresh_token")
    if isinstance(rotated, str) and rotated and rotated != refresh_token:
        if not env_file:
            raise RuntimeError("Spotify rotated its refresh token; configure a local env file to save it")
        from collector.spotify_auth import save_refresh_token

        save_refresh_token(rotated, env_file)
    return payload["access_token"]
