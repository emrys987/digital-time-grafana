"""Command-line entry point for local-only ingestion tasks."""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from collector.activitywatch import DEFAULT_AW_URL, fetch_activitywatch_screen_time
from collector.gcal import fetch_google_calendar_events, refresh_google_access_token
from collector.github import fetch_github_contribution_calendar, fetch_github_events
from collector.ics import normalize_calendar_occurrences, read_calendar_file
from collector.listenbrainz import fetch_listenbrainz_listens
from collector.local_git import scan_local_git_repos
from collector.locations import partition_location_periods
from collector.mac_screen_watcher import run_macos_watcher
from collector.macos_screentime import push_macos_screentime_to_ingest, read_knowledge_screentime_intervals
from collector.normalize import normalize_screen_time
from collector.mac_power import parse_pmset_power_log
from collector.musicbrainz import lookup_artist_genres
from collector.scheduler import configured_sources, weather_status_for_coverage
from collector.spotify import fetch_recently_played, refresh_access_token
from collector.spotify_auth import authorize_spotify, read_env_file
from collector.spotify_history import parse_extended_history_zip
from collector.wakatime import DEFAULT_BASE_URL as WAKATIME_DEFAULT_URL, fetch_wakatime_durations
from collector.storage import (
    get_source_coverage_end,
    list_music_artists_needing_genres,
    list_location_periods,
    upsert_activity_events,
    upsert_location_period,
    upsert_music_artist,
    upsert_music_plays,
    upsert_source_status,
)
from collector.time_range import local_date_bounds_utc
from collector.weather import fetch_forecast_weather, fetch_historical_weather


UTC = timezone.utc


def _configuration() -> dict[str, str]:
    values = read_env_file(os.environ.get("SPOTIFY_ENV_FILE", ".env"))
    values.update(os.environ)
    return values


def _day_range_args(args: argparse.Namespace) -> tuple[datetime, datetime]:
    return local_date_bounds_utc(args.start_date, args.end_date)


def _calendar(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    rows = read_calendar_file(args.path, start_utc, end_utc)
    normalized = normalize_calendar_occurrences(rows)
    upsert_activity_events(normalized)
    upsert_source_status(
        "calendar_ics",
        "complete",
        coverage_start_utc=start_utc.isoformat(),
        coverage_end_utc=end_utc.isoformat(),
        detail=f"Normalized course labels and class intervals from ICS; {len(normalized)} occurrences.",
    )
    print(json.dumps({"source": "calendar_ics", "status": "complete", "occurrences": len(normalized)}))
    return 0


def _github(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    username = os.environ.get("GITHUB_USERNAME", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not username:
        raise ValueError("Set GITHUB_USERNAME in .env")
    result = fetch_github_events(username, token, start_utc, end_utc)
    stored = upsert_activity_events(result["records"])
    upsert_source_status(
        "github",
        result["status"],
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"] or f"Fetched {stored} supported activity records.",
    )
    calendar_days = 0
    try:
        cal = fetch_github_contribution_calendar(username, token, days=365)
        calendar_days = upsert_activity_events(cal["records"])
        upsert_source_status(
            "github",
            "complete",
            coverage_key="calendar",
            coverage_start_utc=cal["coverage_start_utc"],
            coverage_end_utc=cal["coverage_end_utc"],
            detail=f"Synced 365-day contribution calendar ({cal['total_contributions']} contributions).",
        )
    except (ValueError, RuntimeError, OSError):
        pass
    print(json.dumps({"source": "github", "status": result["status"], "records": stored, "calendar_days": calendar_days, "detail": result["detail"]}))
    return 0


def _csv_rows(path: str):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        yield from csv.DictReader(stream)


def _screen_csv(args: argparse.Namespace) -> int:
    rows = [normalize_screen_time(row, "export") for row in _csv_rows(args.path)]
    upsert_activity_events(rows)
    upsert_source_status(
        "screen_time",
        "partial",
        detail=f"Imported {len(rows)} app usage rows; coverage not asserted.",
    )
    print(json.dumps({"source": "screen_time", "status": "partial", "records": len(rows)}))
    return 0


def _enrich_music_artists() -> tuple[int, int]:
    pending = list_music_artists_needing_genres()
    errors = 0
    completed = 0
    for artist in pending:
        try:
            result = lookup_artist_genres(artist["artist_name"])
            upsert_music_artist(
                {
                    "artist_key": artist["artist_key"],
                    "artist_name": artist["artist_name"],
                    "musicbrainz_artist_id": result["musicbrainz_artist_id"],
                    "match_status": result["match_status"],
                },
                result["genres"],
            )
            completed += 1
        except (ValueError, RuntimeError, OSError):
            errors += 1
    status = "partial" if errors else "complete"
    upsert_source_status(
        "musicbrainz_genres",
        status,
        detail=f"Enriched {completed} artist mapping(s); {errors} lookup(s) need retry. Artist names only were queried.",
    )
    return completed, errors


def _spotify_history(args: argparse.Namespace) -> int:
    rows = parse_extended_history_zip(args.path, args.start_date)
    stored = upsert_music_plays(rows)
    first = min((row["played_at_utc"] for row in rows), default=None)
    last = max((row["played_at_utc"] for row in rows), default=None)
    if first and last and first == last:
        last = (datetime.fromisoformat(last) + timedelta(microseconds=1)).isoformat()
    upsert_source_status(
        "spotify",
        "partial",
        coverage_key="export",
        coverage_start_utc=first,
        coverage_end_utc=last,
        detail=f"Imported {stored} allow-listed Spotify export records from {args.start_date}; export does not assert coverage after its latest record.",
    )
    try:
        enriched, errors = _enrich_music_artists()
        genre_status = "partial" if errors else "complete"
    except (ValueError, RuntimeError, OSError):
        enriched, genre_status = 0, "error"
        upsert_source_status("musicbrainz_genres", "error", detail="Genre lookup failed; retry later.")
    print(json.dumps({"source": "spotify", "status": "partial", "records": stored, "artists_enriched": enriched, "genre_status": genre_status}))
    return 0


def _spotify_auth(_: argparse.Namespace) -> int:
    config = _configuration()
    client_id = config.get("SPOTIFY_CLIENT_ID", "")
    if not client_id:
        raise ValueError("Set SPOTIFY_CLIENT_ID in .env first")
    redirect_uri = config.get("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")
    authorize_spotify(client_id, redirect_uri, env_path=os.environ.get("SPOTIFY_ENV_FILE", ".env"))
    return 0


def _spotify_sync(args: argparse.Namespace) -> int:
    config = _configuration()
    client_id = config.get("SPOTIFY_CLIENT_ID", "")
    refresh_token = config.get("SPOTIFY_REFRESH_TOKEN", "")
    if not client_id or not refresh_token:
        upsert_source_status("spotify", "pending", detail="Spotify Client ID and local authorization are not configured.")
        print(json.dumps({"source": "spotify", "status": "pending", "records": 0}))
        return 0
    try:
        cursor = None if getattr(args, "resync_recent", False) else get_source_coverage_end("spotify")
        if cursor is None and not getattr(args, "resync_recent", False):
            cursor = get_source_coverage_end("spotify", coverage_key="export")
        access_token = refresh_access_token(
            client_id,
            refresh_token,
            env_file=config.get("SPOTIFY_ENV_FILE", ".env"),
        )
        result = fetch_recently_played(access_token, cursor)
        stored = upsert_music_plays(result["records"])
        upsert_source_status(
            "spotify",
            result["status"],
            coverage_start_utc=result["coverage_start_utc"],
            coverage_end_utc=result["coverage_end_utc"],
            detail=result["detail"],
        )
        try:
            enriched, genre_errors = _enrich_music_artists()
            genre_status = "partial" if genre_errors else "complete"
        except (ValueError, RuntimeError, OSError):
            enriched, genre_status = 0, "error"
            upsert_source_status("musicbrainz_genres", "error", detail="Genre lookup failed; retry later.")
        print(json.dumps({"source": "spotify", "status": result["status"], "records": stored, "artists_enriched": enriched, "genre_status": genre_status}))
        return 0
    except (ValueError, RuntimeError, OSError):
        upsert_source_status("spotify", "error", detail="Spotify sync failed; re-authorize or retry after checking source status.")
        print(json.dumps({"source": "spotify", "status": "error", "records": 0}))
        return 2


def _mac_power_import(args: argparse.Namespace) -> int:
    content = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8", errors="replace")
    result = parse_pmset_power_log(content)
    stored = upsert_activity_events(result["records"])
    coverage_start = result["coverage_start_utc"]
    coverage_end = result["coverage_end_utc"]
    status = "partial" if coverage_start and coverage_end else "pending"
    if coverage_start and coverage_end and coverage_start == coverage_end:
        coverage_end = (datetime.fromisoformat(coverage_end) + timedelta(microseconds=1)).isoformat()
    upsert_source_status(
        "mac_power",
        status,
        coverage_start_utc=coverage_start,
        coverage_end_utc=coverage_end,
        detail=f"Imported {stored} explicit Sleep-state duration(s) from local pmset diagnostics. Awake time is not work time; retention may be incomplete.",
    )
    print(json.dumps({"source": "mac_power", "status": status, "intervals": stored, "complete_coverage": False}))
    return 0


def _wakatime_sync(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    key = os.environ.get("WAKATIME_API_KEY", "")
    base_url = os.environ.get("WAKATIME_API_URL", WAKATIME_DEFAULT_URL) or WAKATIME_DEFAULT_URL
    result = fetch_wakatime_durations(key, start_utc, end_utc, base_url=base_url)
    stored = upsert_activity_events(result["records"])
    upsert_source_status(
        "wakatime",
        result["status"],
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"],
    )
    print(json.dumps({"source": "wakatime", "status": result["status"], "records": stored}))
    return 0


def _listenbrainz_sync(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    username = os.environ.get("LISTENBRAINZ_USERNAME", "")
    token = os.environ.get("LISTENBRAINZ_TOKEN", "")
    result = fetch_listenbrainz_listens(username, start_utc, end_utc, token=token)
    stored = upsert_music_plays(result["records"])
    upsert_source_status(
        "listenbrainz",
        result["status"],
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"],
    )
    try:
        enriched, errors = _enrich_music_artists()
        genre_status = "partial" if errors else "complete"
    except (ValueError, RuntimeError, OSError):
        enriched, genre_status = 0, "error"
        upsert_source_status("musicbrainz_genres", "error", detail="Genre lookup failed; retry later.")
    print(
        json.dumps(
            {
                "source": "listenbrainz",
                "status": result["status"],
                "records": stored,
                "artists_enriched": enriched,
                "genre_status": genre_status,
            }
        )
    )
    return 0


def _google_calendar_sync(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "")
    refresh_token = os.environ.get("GOOGLE_REFRESH_TOKEN", "")
    calendar_id = os.environ.get("GOOGLE_CALENDAR_ID", "primary") or "primary"
    access_token = refresh_google_access_token(client_id, client_secret, refresh_token)
    result = fetch_google_calendar_events(access_token, start_utc, end_utc, calendar_id=calendar_id)
    stored = upsert_activity_events(result["records"])
    upsert_source_status(
        "google_calendar",
        result["status"],
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"],
    )
    print(json.dumps({"source": "google_calendar", "status": result["status"], "records": stored}))
    return 0


def _weather_default() -> dict[str, object] | None:
    latitude = os.environ.get("WEATHER_LATITUDE", "")
    longitude = os.environ.get("WEATHER_LONGITUDE", "")
    label = os.environ.get("WEATHER_LOCATION_LABEL", "")
    if not (latitude or longitude or label):
        return None
    if not latitude or not longitude or not label:
        raise ValueError("Set WEATHER_LOCATION_LABEL, WEATHER_LATITUDE, and WEATHER_LONGITUDE together in .env")
    return {
        "location_id": "default",
        "label": label,
        "latitude": float(latitude),
        "longitude": float(longitude),
    }


def _location_segments(start_utc: datetime, end_utc: datetime) -> list[dict[str, object]]:
    periods = list_location_periods(start_utc, end_utc)
    return partition_location_periods(
        start_utc,
        end_utc,
        periods,
        default_location=_weather_default(),
    )


def _fetch_historical_segments(
    start_utc: datetime, end_utc: datetime
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    rows: list[dict[str, object]] = []
    coverage: list[dict[str, object]] = []
    for segment in _location_segments(start_utc, end_utc):
        segment_start = segment["start_utc"]
        segment_end = segment["end_utc"]
        api_start = segment_start.date()
        api_end = (segment_end - timedelta(microseconds=1)).date()
        fetched = fetch_historical_weather(
            segment["latitude"],
            segment["longitude"],
            api_start,
            api_end,
            location_id=segment["location_id"],
            location_label=segment["label"],
        )
        rows.extend(
            row
            for row in fetched
            if segment_start <= datetime.fromisoformat(row["occurred_at_utc"]) < segment_end
        )
        coverage.append(segment)
    return rows, coverage


def _fetch_forecast_segments(days: int) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    start_utc = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    end_utc = start_utc + timedelta(days=days)
    rows: list[dict[str, object]] = []
    coverage: list[dict[str, object]] = []
    for segment in _location_segments(start_utc, end_utc):
        fetched = fetch_forecast_weather(
            segment["latitude"],
            segment["longitude"],
            location_id=segment["location_id"],
            location_label=segment["label"],
            forecast_days=days,
        )
        selected = [
            row
            for row in fetched
            if segment["start_utc"] <= datetime.fromisoformat(row["occurred_at_utc"]) < segment["end_utc"]
        ]
        rows.extend(selected)
        if selected:
            coverage.append(
                {
                    **segment,
                    "start_utc": min(datetime.fromisoformat(row["occurred_at_utc"]) for row in selected),
                    "end_utc": max(datetime.fromisoformat(row["occurred_at_utc"]) for row in selected) + timedelta(hours=1),
                }
            )
    return rows, coverage


def _set_location(args: argparse.Namespace) -> int:
    starts_at_utc, _ = local_date_bounds_utc(args.start_date, args.start_date)
    ends_at_utc = None
    if args.end_date:
        _, ends_at_utc = local_date_bounds_utc(args.end_date, args.end_date)
    location = {
        "location_id": args.location_id,
        "label": args.label,
        "latitude": args.latitude,
        "longitude": args.longitude,
    }
    upsert_location_period(location, starts_at_utc, ends_at_utc)
    print(json.dumps({"location_period": "saved", "location_id": args.location_id}))
    return 0


def _weather_history(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    rows, coverage = _fetch_historical_segments(start_utc, end_utc)
    if not coverage:
        upsert_source_status(
            "weather",
            "pending",
            coverage_key="historical:unconfigured",
            detail="No date-effective location or default weather location covers this range.",
        )
        print(json.dumps({"source": "weather", "status": "pending", "records": 0, "segments": 0}))
        return 0
    upsert_activity_events(rows)
    for segment in coverage:
        upsert_source_status(
            "weather",
            "complete",
            coverage_start_utc=segment["start_utc"].isoformat(),
            coverage_end_utc=segment["end_utc"].isoformat(),
            coverage_key=f"historical:{segment['location_id']}",
            detail=f"Imported historical reanalysis hours for {segment['location_id']}.",
        )
    print(json.dumps({"source": "weather", "data_kind": "historical_reanalysis", "records": len(rows), "segments": len(coverage)}))
    return 0


def _weather_forecast(args: argparse.Namespace) -> int:
    rows, coverage = _fetch_forecast_segments(args.days)
    upsert_activity_events(rows)
    for segment in coverage:
        upsert_source_status(
            "weather",
            "partial",
            coverage_start_utc=segment["start_utc"].isoformat(),
            coverage_end_utc=segment["end_utc"].isoformat(),
            coverage_key=f"forecast:{segment['location_id']}",
            detail=f"Imported forecast hours for {segment['location_id']}; values are not historical observations.",
        )
    print(json.dumps({"source": "weather", "data_kind": "forecast", "records": len(rows), "segments": len(coverage)}))
    return 0


def _daily_refresh(_: argparse.Namespace) -> int:
    today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    start_date = "2025-01-01"
    end_date = today.isoformat()
    configured = configured_sources(os.environ)
    statuses: dict[str, str] = {}

    if configured["github"]:
        try:
            start_utc, end_utc = local_date_bounds_utc(start_date, end_date)
            result = fetch_github_events(
                os.environ["GITHUB_USERNAME"], os.environ["GITHUB_TOKEN"], start_utc, end_utc
            )
            count = upsert_activity_events(result["records"])
            upsert_source_status(
                "github",
                result["status"],
                coverage_start_utc=result["coverage_start_utc"],
                coverage_end_utc=result["coverage_end_utc"],
                detail=result["detail"] or f"Daily refresh stored {count} GitHub events.",
            )
            statuses["github"] = result["status"]
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("github", "error", detail="Daily refresh failed; see local collector status.")
            statuses["github"] = "error"
    else:
        upsert_source_status("github", "pending", detail="GitHub token and username are not configured.")
        statuses["github"] = "pending"

    if configured["weather"]:
        try:
            archive_end = max(date.fromisoformat(start_date), today - timedelta(days=5))
            history_start_utc, history_end_utc = local_date_bounds_utc(start_date, archive_end.isoformat())
            historical, historical_coverage = _fetch_historical_segments(history_start_utc, history_end_utc)
            upsert_activity_events(historical)
            for segment in historical_coverage:
                upsert_source_status(
                    "weather",
                    "complete",
                    coverage_key=f"historical:{segment['location_id']}",
                    coverage_start_utc=segment["start_utc"].isoformat(),
                    coverage_end_utc=segment["end_utc"].isoformat(),
                    detail=f"Daily refresh stored historical reanalysis for {segment['location_id']}.",
                )
            forecast, forecast_coverage = _fetch_forecast_segments(7)
            upsert_activity_events(forecast)
            for segment in forecast_coverage:
                upsert_source_status(
                    "weather",
                    "partial",
                    coverage_key=f"forecast:{segment['location_id']}",
                    coverage_start_utc=segment["start_utc"].isoformat(),
                    coverage_end_utc=segment["end_utc"].isoformat(),
                    detail=f"Daily refresh stored forecast hours for {segment['location_id']}.",
                )
            statuses["weather"] = weather_status_for_coverage(bool(historical_coverage), bool(forecast_coverage))
            upsert_source_status(
                "weather",
                statuses["weather"],
                coverage_key="default",
                detail=(
                    "Historical weather coverage is complete; forecast rows remain separately labeled."
                    if statuses["weather"] == "complete"
                    else "Only forecast weather data is available; it is not historical observation."
                    if statuses["weather"] == "partial"
                    else "No weather history or forecast coverage was returned."
                ),
            )
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("weather", "error", detail="Daily refresh failed; see local collector status.")
            statuses["weather"] = "error"
    else:
        upsert_source_status("weather", "pending", detail="Weather label and approximate coordinates are not configured.")
        statuses["weather"] = "pending"

    if get_source_coverage_end("screen_time") is None:
        upsert_source_status(
            "screen_time",
            "pending",
            detail="Run the local macOS foreground app watcher, ActivityWatch sync, or metadata CSV importer.",
        )
        statuses["screen_time"] = "pending"
    else:
        statuses["screen_time"] = "partial"

    if configured["wakatime"]:
        try:
            waka_start = max(date.fromisoformat(start_date), today - timedelta(days=14)).isoformat()
            waka_start_utc, waka_end_utc = local_date_bounds_utc(waka_start, end_date)
            base_url = os.environ.get("WAKATIME_API_URL", WAKATIME_DEFAULT_URL) or WAKATIME_DEFAULT_URL
            waka_result = fetch_wakatime_durations(
                os.environ["WAKATIME_API_KEY"], waka_start_utc, waka_end_utc, base_url=base_url
            )
            upsert_activity_events(waka_result["records"])
            upsert_source_status(
                "wakatime",
                waka_result["status"],
                coverage_start_utc=waka_result["coverage_start_utc"],
                coverage_end_utc=waka_result["coverage_end_utc"],
                detail=waka_result["detail"],
            )
            statuses["wakatime"] = waka_result["status"]
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("wakatime", "error", detail="Daily WakaTime sync failed; check WAKATIME_API_KEY.")
            statuses["wakatime"] = "error"
    else:
        upsert_source_status("wakatime", "pending", detail="WakaTime / Wakapi API key is not configured.")
        statuses["wakatime"] = "pending"

    if configured["listenbrainz"]:
        try:
            lb_cursor = get_source_coverage_end("listenbrainz")
            lb_start_utc, lb_end_utc = local_date_bounds_utc(start_date, end_date)
            if lb_cursor is not None and lb_cursor < lb_end_utc:
                lb_start_utc = lb_cursor
            lb_result = fetch_listenbrainz_listens(
                os.environ["LISTENBRAINZ_USERNAME"],
                lb_start_utc,
                lb_end_utc,
                token=os.environ.get("LISTENBRAINZ_TOKEN", ""),
            )
            upsert_music_plays(lb_result["records"])
            upsert_source_status(
                "listenbrainz",
                lb_result["status"],
                coverage_start_utc=lb_result["coverage_start_utc"],
                coverage_end_utc=lb_result["coverage_end_utc"],
                detail=lb_result["detail"],
            )
            _enrich_music_artists()
            statuses["listenbrainz"] = lb_result["status"]
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("listenbrainz", "error", detail="Daily ListenBrainz sync failed.")
            statuses["listenbrainz"] = "error"
    else:
        upsert_source_status("listenbrainz", "pending", detail="ListenBrainz username is not configured.")
        statuses["listenbrainz"] = "pending"

    if configured["google_calendar"]:
        try:
            gcal_start_utc, gcal_end_utc = local_date_bounds_utc(start_date, end_date)
            gcal_access = refresh_google_access_token(
                os.environ["GOOGLE_CLIENT_ID"],
                os.environ["GOOGLE_CLIENT_SECRET"],
                os.environ["GOOGLE_REFRESH_TOKEN"],
            )
            gcal_result = fetch_google_calendar_events(
                gcal_access,
                gcal_start_utc,
                gcal_end_utc,
                calendar_id=os.environ.get("GOOGLE_CALENDAR_ID", "primary") or "primary",
            )
            upsert_activity_events(gcal_result["records"])
            upsert_source_status(
                "google_calendar",
                gcal_result["status"],
                coverage_start_utc=gcal_result["coverage_start_utc"],
                coverage_end_utc=gcal_result["coverage_end_utc"],
                detail=gcal_result["detail"],
            )
            statuses["google_calendar"] = gcal_result["status"]
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("google_calendar", "error", detail="Daily Google Calendar sync failed.")
            statuses["google_calendar"] = "error"
    else:
        upsert_source_status("google_calendar", "pending", detail="Google Calendar OAuth credentials are not configured.")
        statuses["google_calendar"] = "pending"
    if configured["spotify"]:
        try:
            cursor = get_source_coverage_end("spotify")
            if cursor is None:
                cursor = get_source_coverage_end("spotify", coverage_key="export")
            access_token = refresh_access_token(
                os.environ["SPOTIFY_CLIENT_ID"],
                os.environ["SPOTIFY_REFRESH_TOKEN"],
                env_file=os.environ.get("SPOTIFY_ENV_FILE"),
            )
            result = fetch_recently_played(access_token, cursor)
            upsert_music_plays(result["records"])
            upsert_source_status(
                "spotify", result["status"],
                coverage_start_utc=result["coverage_start_utc"],
                coverage_end_utc=result["coverage_end_utc"], detail=result["detail"],
            )
            _enrich_music_artists()
            statuses["spotify"] = result["status"]
        except (ValueError, RuntimeError, OSError):
            upsert_source_status("spotify", "error", detail="Daily Spotify sync failed; check authorization and local source status.")
            statuses["spotify"] = "error"
    else:
        upsert_source_status("spotify", "pending", detail="Spotify Client ID and local authorization are not configured.")
        statuses["spotify"] = "pending"
    print(json.dumps({"daily_refresh": statuses, "date": end_date}))
    return 0


def _serve_mood(args: argparse.Namespace) -> int:
    from collector.mood_api import serve

    serve(args.host, args.port)
    return 0


def _serve_ingest(args: argparse.Namespace) -> int:
    from collector.ingest_api import serve_ingest

    serve_ingest(args.host, args.port)
    return 0


def _watch_mac_screen(args: argparse.Namespace) -> int:
    config = _configuration()
    token = config.get("LOCAL_INGEST_TOKEN", "")
    if not token:
        raise ValueError("Set LOCAL_INGEST_TOKEN in .env before running watch-mac-screen")
    pushed = run_macos_watcher(
        ingest_url=args.ingest_url,
        ingest_token=token,
        poll_seconds=args.poll_seconds,
        flush_seconds=args.flush_seconds,
        idle_threshold_seconds=args.idle_seconds,
        duration_limit_seconds=args.duration_seconds,
    )
    print(json.dumps({"source": "screen_time", "method": "mac_screen_watcher", "pushed": pushed}))
    return 0


def _sync_macos_screentime(args: argparse.Namespace) -> int:
    config = _configuration()
    token = config.get("LOCAL_INGEST_TOKEN", "")
    if not token:
        raise ValueError("Set LOCAL_INGEST_TOKEN in .env before running sync-macos-screentime")
    end_utc = datetime.now(UTC)
    start_utc = end_utc - timedelta(days=max(1, min(args.days, 60)))
    try:
        extracted = read_knowledge_screentime_intervals(start_utc, end_utc)
    except PermissionError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    stored = push_macos_screentime_to_ingest(
        extracted["intervals"],
        ingest_url=args.ingest_url,
        ingest_token=token,
        coverage_start_utc=extracted["coverage_start_utc"],
        coverage_end_utc=extracted["coverage_end_utc"],
    )
    print(
        json.dumps(
            {
                "source": "screen_time",
                "method": "macos_knowledge_db",
                "intervals": len(extracted["intervals"]),
                "stored": stored,
            }
        )
    )
    return 0


def _activitywatch_sync(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    base_url = os.environ.get("ACTIVITYWATCH_URL", DEFAULT_AW_URL) or DEFAULT_AW_URL
    result = fetch_activitywatch_screen_time(start_utc, end_utc, base_url=base_url)
    stored = upsert_activity_events(result["records"])
    upsert_source_status(
        "screen_time",
        result["status"],
        coverage_key="activitywatch",
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"],
    )
    print(json.dumps({"source": "screen_time", "method": "activitywatch", "status": result["status"], "records": stored}))
    return 0


def _local_git_scan(args: argparse.Namespace) -> int:
    start_utc, end_utc = _day_range_args(args)
    result = scan_local_git_repos(args.repos, start_utc, end_utc, author=args.author or "")
    if args.ingest_url:
        config = _configuration()
        token = config.get("LOCAL_INGEST_TOKEN", "")
        if not token:
            raise ValueError("Set LOCAL_INGEST_TOKEN in .env to push git commits to ingest-api")
        if not result["records"]:
            print(json.dumps({"source": "local_git", "status": result["status"], "records": 0}))
            return 0
        from collector.http import request_json

        commits_payload = [
            {
                "repository": row["repository"],
                "commit_hash": row["source_record_id"].split(":", 1)[1],
                "authored_at": row["occurred_at_utc"],
            }
            for row in result["records"]
        ]
        response = request_json(
            args.ingest_url.rstrip("/") + "/v1/git-commits",
            method="POST",
            headers={"Authorization": f"Bearer {token}"},
            body={"commits": commits_payload},
            timeout=15,
        )
        print(json.dumps({"source": "local_git", "status": "partial", "records": response.get("stored", 0)}))
        return 0

    stored = upsert_activity_events(result["records"])
    upsert_source_status(
        "local_git",
        result["status"],
        coverage_start_utc=result["coverage_start_utc"],
        coverage_end_utc=result["coverage_end_utc"],
        detail=result["detail"],
    )
    print(json.dumps({"source": "local_git", "status": result["status"], "records": stored}))
    return 0


def _add_date_range(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--start-date", required=True, help="Inclusive local date, YYYY-MM-DD")
    parser.add_argument("--end-date", required=True, help="Inclusive local date, YYYY-MM-DD")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local digital-time data collectors")
    subparsers = parser.add_subparsers(dest="command", required=True)

    calendar = subparsers.add_parser("import-calendar", help="Import only course labels and times from ICS")
    calendar.add_argument("path")
    _add_date_range(calendar)
    calendar.set_defaults(run=_calendar)

    github = subparsers.add_parser("sync-github", help="Fetch GitHub user activity through the read-only API")
    _add_date_range(github)
    github.set_defaults(run=_github)

    screen_csv = subparsers.add_parser("import-screen-csv", help="Import app-level screen-time totals")
    screen_csv.add_argument("path")
    screen_csv.set_defaults(run=_screen_csv)

    spotify_history = subparsers.add_parser("import-spotify-history", help="Import allow-listed rows from a Spotify Extended Streaming History ZIP")
    spotify_history.add_argument("path")
    spotify_history.add_argument("--start-date", default="2025-01-01", help="Inclusive Europe/Istanbul date")
    spotify_history.set_defaults(run=_spotify_history)

    spotify_auth = subparsers.add_parser("spotify-auth", help="Authorize read-only recent listening history using local PKCE")
    spotify_auth.set_defaults(run=_spotify_auth)

    spotify_sync = subparsers.add_parser("sync-spotify", help="Fetch Spotify recent listening metadata")
    spotify_sync.add_argument("--resync-recent", action="store_true", help="Re-fetch the latest 50 tracks ignoring cursor to backfill metadata")
    spotify_sync.set_defaults(run=_spotify_sync)

    mac_power = subparsers.add_parser("import-mac-power-log", help="Import explicit Sleep/Wake intervals from a local pmset log")
    mac_power.add_argument("path", help="Log file path or - to read stdin")
    mac_power.set_defaults(run=_mac_power_import)

    wakatime = subparsers.add_parser("sync-wakatime", help="Fetch allow-listed IDE coding intervals from WakaTime or Wakapi")
    _add_date_range(wakatime)
    wakatime.set_defaults(run=_wakatime_sync)

    listenbrainz = subparsers.add_parser("sync-listenbrainz", help="Fetch paginated listen history from ListenBrainz")
    _add_date_range(listenbrainz)
    listenbrainz.set_defaults(run=_listenbrainz_sync)

    gcal = subparsers.add_parser("sync-google-calendar", help="Fetch timed schedule intervals from Google Calendar REST v3")
    _add_date_range(gcal)
    gcal.set_defaults(run=_google_calendar_sync)

    weather = subparsers.add_parser("weather-history", help="Import historical hourly weather context")
    _add_date_range(weather)
    weather.set_defaults(run=_weather_history)

    forecast = subparsers.add_parser("weather-forecast", help="Import hourly forecast context")
    forecast.add_argument("--days", type=int, default=7)
    forecast.set_defaults(run=_weather_forecast)

    location = subparsers.add_parser("set-location", help="Set a date-effective weather location period")
    location.add_argument("--location-id", required=True)
    location.add_argument("--label", required=True)
    location.add_argument("--latitude", type=float, required=True)
    location.add_argument("--longitude", type=float, required=True)
    location.add_argument("--start-date", required=True, help="Inclusive local date, YYYY-MM-DD")
    location.add_argument("--end-date", help="Inclusive local date; omit for open-ended period")
    location.set_defaults(run=_set_location)

    daily = subparsers.add_parser("daily-refresh", help="Refresh configured sources without inferring missing activity")
    daily.set_defaults(run=_daily_refresh)

    mood = subparsers.add_parser("serve-mood", help="Serve the local 1-5 mood endpoint used by the panel buttons")
    mood.add_argument("--host", default="127.0.0.1")
    mood.add_argument("--port", type=int, default=8091)
    mood.set_defaults(run=_serve_mood)

    ingest = subparsers.add_parser("serve-ingest", help="Serve the local authenticated ingestion API for host/browser collectors")
    ingest.add_argument("--host", default="127.0.0.1")
    ingest.add_argument("--port", type=int, default=8092)
    ingest.set_defaults(run=_serve_ingest)

    mac_watch = subparsers.add_parser("watch-mac-screen", help="Sample frontmost macOS app names and push active intervals to ingest-api")
    mac_watch.add_argument("--ingest-url", default="http://127.0.0.1:8092")
    mac_watch.add_argument("--poll-seconds", type=float, default=5.0)
    mac_watch.add_argument("--flush-seconds", type=float, default=60.0)
    mac_watch.add_argument("--idle-seconds", type=float, default=180.0)
    mac_watch.add_argument("--duration-seconds", type=float, default=None, help="Optional run bound; omit to run continuously")
    mac_watch.set_defaults(run=_watch_mac_screen)

    mac_st = subparsers.add_parser("sync-macos-screentime", help="Read macOS Screen Time (knowledgeC.db) read-only and push to local ingest-api")
    mac_st.add_argument("--days", type=int, default=30, help="Days of Screen Time history to read (default: 30)")
    mac_st.add_argument("--ingest-url", default="http://127.0.0.1:8092")
    mac_st.set_defaults(run=_sync_macos_screentime)

    aw = subparsers.add_parser("sync-activitywatch", help="Import active app intervals from a local ActivityWatch server without window titles")
    _add_date_range(aw)
    aw.set_defaults(run=_activitywatch_sync)

    local_git = subparsers.add_parser("scan-local-git", help="Scan local git repositories for authored commit timestamps without messages")
    local_git.add_argument("repos", nargs="+", help="One or more local git repository directories")
    _add_date_range(local_git)
    local_git.add_argument("--author", default="", help="Optional git --author filter")
    local_git.add_argument("--ingest-url", default="", help="Optional http://127.0.0.1:8092 push URL for host execution")
    local_git.set_defaults(run=_local_git_scan)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.run(args)
    except (ValueError, RuntimeError, OSError) as exc:
        # Error strings are intentionally not printed; API error bodies and file paths can be sensitive.
        print(f"Collector stopped: {type(exc).__name__}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
