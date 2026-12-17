"""PostgreSQL persistence with stable source-key upserts."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from typing import Any, Iterable


DATASET_KINDS = {"personal", "synthetic"}
ACTIVITY_COLUMNS = (
    "dataset_kind",
    "source",
    "source_record_id",
    "event_type",
    "occurred_at_utc",
    "timestamp_precision",
    "source_timezone",
    "source_method",
    "repository",
    "course_label",
    "application_name",
    "app_category",
    "operating_system",
    "start_utc",
    "end_utc",
    "duration_seconds",
    "quantity",
    "unit",
    "location_id",
    "location_label",
    "temperature_c",
    "precipitation_probability",
    "precipitation_mm",
    "weather_code",
    "data_kind",
    "source_model",
    "metadata",
)

MUSIC_PLAY_COLUMNS = (
    "dataset_kind",
    "source_record_id",
    "played_at_utc",
    "source_timezone",
    "source_method",
    "track_id",
    "track_name",
    "artist_key",
    "artist_id",
    "artist_name",
    "listened_ms",
    "track_duration_ms",
    "start_utc",
    "end_utc",
)


def activity_values(record: dict[str, Any], dataset_kind: str) -> dict[str, Any]:
    """Map only canonical allow-listed fields into the database contract."""
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    for required in ("source", "source_record_id", "event_type", "occurred_at_utc"):
        if not record.get(required):
            raise ValueError(f"Activity record requires {required}")
    timestamp = datetime.fromisoformat(record["occurred_at_utc"].replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("occurred_at_utc must be timezone-aware")
    mapped = {column: None for column in ACTIVITY_COLUMNS}
    mapped.update(
        {
            "dataset_kind": dataset_kind,
            "source": record["source"],
            "source_record_id": record["source_record_id"],
            "event_type": record["event_type"],
            "occurred_at_utc": timestamp.astimezone(timezone.utc).isoformat(),
            "timestamp_precision": record.get("timestamp_precision", "second"),
            "source_timezone": record.get("source_timezone", "UTC"),
            "source_method": record.get("source_method"),
            "metadata": json.dumps({}, separators=(",", ":")),
        }
    )
    for column in ACTIVITY_COLUMNS:
        if column in record and column not in {"dataset_kind", "source", "source_record_id", "event_type", "occurred_at_utc", "metadata"}:
            mapped[column] = record[column]
    return mapped


def _aware_utc(value: str | None, field: str, *, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not value:
        raise ValueError(f"{field} is required")
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()


def music_play_values(record: dict[str, Any], dataset_kind: str = "personal") -> dict[str, Any]:
    """Validate and normalize allow-listed Spotify play fields."""
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    for required in ("source_record_id", "track_name", "artist_key", "artist_name"):
        if not record.get(required):
            raise ValueError(f"Music play requires {required}")
    method = record.get("source_method")
    if method not in {"api", "export"}:
        raise ValueError("Spotify source_method must be api or export")
    listened_ms = record.get("listened_ms")
    if listened_ms is not None:
        if isinstance(listened_ms, bool) or int(listened_ms) != float(listened_ms) or int(listened_ms) < 0:
            raise ValueError("listened_ms must be a non-negative integer or null")
        listened_ms = int(listened_ms)
    track_duration_ms = record.get("track_duration_ms")
    if track_duration_ms is not None:
        if isinstance(track_duration_ms, bool) or int(track_duration_ms) != float(track_duration_ms) or int(track_duration_ms) < 0:
            raise ValueError("track_duration_ms must be a non-negative integer or null")
        track_duration_ms = int(track_duration_ms)
    played_at = _aware_utc(record.get("played_at_utc"), "played_at_utc")
    start = _aware_utc(record.get("start_utc"), "start_utc", optional=True)
    end = _aware_utc(record.get("end_utc"), "end_utc", optional=True)
    if (start is None) != (end is None):
        raise ValueError("Spotify listening interval requires both start_utc and end_utc")
    if start and datetime.fromisoformat(start) >= datetime.fromisoformat(end):
        raise ValueError("Spotify listening interval must have positive duration")
    return {
        "dataset_kind": dataset_kind,
        "source_record_id": str(record["source_record_id"]),
        "played_at_utc": played_at,
        "source_timezone": record.get("source_timezone") or "UTC",
        "source_method": method,
        "track_id": record.get("track_id") or None,
        "track_name": str(record["track_name"]),
        "artist_key": str(record["artist_key"]),
        "artist_id": record.get("artist_id") or None,
        "artist_name": str(record["artist_name"]),
        "listened_ms": listened_ms,
        "track_duration_ms": track_duration_ms,
        "start_utc": start,
        "end_utc": end,
    }


def music_artist_values(record: dict[str, Any], dataset_kind: str = "personal") -> dict[str, Any]:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    for required in ("artist_key", "artist_name", "match_status"):
        if not record.get(required):
            raise ValueError(f"Music artist requires {required}")
    status = record["match_status"]
    if status not in {"matched", "ambiguous", "unmatched"}:
        raise ValueError("Unsupported MusicBrainz match status")
    mbid = record.get("musicbrainz_artist_id") or None
    if (status == "matched") != bool(mbid):
        raise ValueError("Matched artists require a MusicBrainz ID; other states must not have one")
    return {
        "dataset_kind": dataset_kind,
        "artist_key": str(record["artist_key"]),
        "artist_name": str(record["artist_name"]),
        "musicbrainz_artist_id": mbid,
        "match_status": status,
    }


def artist_genre_values(record: dict[str, Any], dataset_kind: str = "personal") -> dict[str, Any]:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    genre = record.get("genre_name")
    if not record.get("artist_key") or not isinstance(genre, str) or not genre.strip():
        raise ValueError("Artist genre requires artist_key and a non-empty genre_name")
    return {
        "dataset_kind": dataset_kind,
        "artist_key": str(record["artist_key"]),
        "genre_name": genre.strip(),
    }


def location_period_values(
    location_id: str, starts_at_utc: datetime, ends_at_utc: datetime | None
) -> dict[str, Any]:
    if not location_id:
        raise ValueError("location_id is required")
    if starts_at_utc.tzinfo is None or (ends_at_utc and ends_at_utc.tzinfo is None):
        raise ValueError("Location period timestamps must include timezone information")
    start = starts_at_utc.astimezone(timezone.utc)
    end = ends_at_utc.astimezone(timezone.utc) if ends_at_utc else None
    if end and start >= end:
        raise ValueError("Location period start must be before end")
    return {
        "location_id": location_id,
        "starts_at_utc": start.isoformat(),
        "ends_at_utc": end.isoformat() if end else None,
    }


def connect(database_url: str | None = None):
    url = database_url or os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL is required")
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("Install collector dependencies with pip install -r requirements.txt") from exc
    return psycopg.connect(url, connect_timeout=10)


_INSERT_SQL = f"""
INSERT INTO activity_events ({", ".join(ACTIVITY_COLUMNS)})
VALUES ({", ".join(["%s"] * (len(ACTIVITY_COLUMNS) - 1))}, %s::jsonb)
ON CONFLICT (dataset_kind, source, source_record_id) DO UPDATE SET
    {", ".join(f"{column} = EXCLUDED.{column}" for column in ACTIVITY_COLUMNS[3:])},
    collected_at_utc = now()
"""


def upsert_activity_events(
    records: Iterable[dict[str, Any]], dataset_kind: str = "personal", connection: Any = None
) -> int:
    rows = [activity_values(record, dataset_kind) for record in records]
    if not rows:
        return 0
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(_INSERT_SQL, [tuple(row[column] for column in ACTIVITY_COLUMNS) for row in rows])
        if owns_connection:
            connection.commit()
        return len(rows)
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def upsert_music_plays(
    records: Iterable[dict[str, Any]], dataset_kind: str = "personal", connection: Any = None
) -> int:
    rows = [music_play_values(record, dataset_kind) for record in records]
    if not rows:
        return 0
    owns_connection = connection is None
    connection = connection or connect()
    columns = MUSIC_PLAY_COLUMNS
    sql = f"""
        INSERT INTO music_plays ({", ".join(columns)})
        VALUES ({", ".join(["%s"] * len(columns))})
        ON CONFLICT (dataset_kind, source_record_id) DO UPDATE SET
            played_at_utc = EXCLUDED.played_at_utc,
            source_timezone = EXCLUDED.source_timezone,
            source_method = CASE WHEN EXCLUDED.listened_ms IS NOT NULL THEN 'export' ELSE music_plays.source_method END,
            track_id = COALESCE(EXCLUDED.track_id, music_plays.track_id),
            track_name = EXCLUDED.track_name,
            artist_key = EXCLUDED.artist_key,
            artist_id = COALESCE(EXCLUDED.artist_id, music_plays.artist_id),
            artist_name = EXCLUDED.artist_name,
            listened_ms = COALESCE(EXCLUDED.listened_ms, music_plays.listened_ms),
            track_duration_ms = COALESCE(EXCLUDED.track_duration_ms, music_plays.track_duration_ms),
            start_utc = COALESCE(EXCLUDED.start_utc, music_plays.start_utc),
            end_utc = COALESCE(EXCLUDED.end_utc, music_plays.end_utc),
            collected_at_utc = now()
    """
    try:
        with connection.cursor() as cursor:
            cursor.executemany(sql, [tuple(row[column] for column in columns) for row in rows])
        if owns_connection:
            connection.commit()
        return len(rows)
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def upsert_music_artist(
    record: dict[str, Any], genres: Iterable[str], dataset_kind: str = "personal", connection: Any = None
) -> None:
    artist = music_artist_values(record, dataset_kind)
    genre_rows = [artist_genre_values({"artist_key": artist["artist_key"], "genre_name": genre}, dataset_kind) for genre in genres]
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO music_artists
                   (dataset_kind, artist_key, artist_name, musicbrainz_artist_id, match_status, updated_at_utc)
                   VALUES (%s, %s, %s, %s, %s, now())
                   ON CONFLICT (dataset_kind, artist_key) DO UPDATE SET
                     artist_name = EXCLUDED.artist_name,
                     musicbrainz_artist_id = EXCLUDED.musicbrainz_artist_id,
                     match_status = EXCLUDED.match_status,
                     updated_at_utc = now()""",
                (artist["dataset_kind"], artist["artist_key"], artist["artist_name"],
                 artist["musicbrainz_artist_id"], artist["match_status"]),
            )
            cursor.execute(
                "DELETE FROM music_artist_genres WHERE dataset_kind = %s AND artist_key = %s",
                (artist["dataset_kind"], artist["artist_key"]),
            )
            if genre_rows:
                cursor.executemany(
                    """INSERT INTO music_artist_genres (dataset_kind, artist_key, genre_name)
                       VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""",
                    [(row["dataset_kind"], row["artist_key"], row["genre_name"]) for row in genre_rows],
                )
        if owns_connection:
            connection.commit()
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def list_music_artists_needing_genres(dataset_kind: str = "personal", connection: Any = None) -> list[dict[str, Any]]:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT p.artist_key, p.artist_id, p.artist_name
                   FROM music_plays p
                   LEFT JOIN music_artists a
                     ON a.dataset_kind = p.dataset_kind AND a.artist_key = p.artist_key
                   WHERE p.dataset_kind = %s AND a.artist_key IS NULL
                   GROUP BY p.artist_key, p.artist_id, p.artist_name
                   ORDER BY p.artist_name""",
                (dataset_kind,),
            )
            return [dict(zip(("artist_key", "artist_id", "artist_name"), row)) for row in cursor.fetchall()]
    finally:
        if owns_connection:
            connection.close()


def get_source_coverage_end(
    source: str, *, dataset_kind: str = "personal", coverage_key: str = "default", connection: Any = None
) -> datetime | None:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT coverage_end_utc FROM source_status WHERE dataset_kind = %s AND source = %s AND coverage_key = %s",
                (dataset_kind, source, coverage_key),
            )
            result = cursor.fetchone()
            return result[0] if result else None
    finally:
        if owns_connection:
            connection.close()


def upsert_source_status(
    source: str,
    status: str,
    *,
    dataset_kind: str = "personal",
    coverage_start_utc: str | None = None,
    coverage_end_utc: str | None = None,
    coverage_key: str = "default",
    detail: str | None = None,
    connection: Any = None,
) -> None:
    if dataset_kind not in DATASET_KINDS:
        raise ValueError("dataset_kind must be personal or synthetic")
    if status not in {"pending", "complete", "partial", "error", "not_available"}:
        raise ValueError("Unsupported source status")
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO source_status
                   (dataset_kind, source, coverage_key, status, attempted_at_utc, coverage_start_utc,
                    coverage_end_utc, last_success_at_utc, detail)
                   VALUES (%s, %s, %s, %s, now(), %s, %s,
                           CASE WHEN %s IN ('complete', 'partial') THEN now() ELSE NULL END, %s)
                   ON CONFLICT (dataset_kind, source, coverage_key) DO UPDATE SET
                     status = EXCLUDED.status,
                     attempted_at_utc = EXCLUDED.attempted_at_utc,
                     coverage_start_utc = EXCLUDED.coverage_start_utc,
                     coverage_end_utc = EXCLUDED.coverage_end_utc,
                     last_success_at_utc = COALESCE(EXCLUDED.last_success_at_utc, source_status.last_success_at_utc),
                     detail = EXCLUDED.detail""",
                (dataset_kind, source, coverage_key, status, coverage_start_utc, coverage_end_utc, status, detail),
            )
        if owns_connection:
            connection.commit()
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def upsert_location_period(
    location: dict[str, Any],
    starts_at_utc: datetime,
    ends_at_utc: datetime | None,
    connection: Any = None,
) -> None:
    values = location_period_values(location["location_id"], starts_at_utc, ends_at_utc)
    latitude = float(location["latitude"])
    longitude = float(location["longitude"])
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Location coordinates are outside valid ranges")
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO locations (location_id, label, latitude, longitude, timezone)
                   VALUES (%s, %s, %s, %s, 'Europe/Istanbul')
                   ON CONFLICT (location_id) DO UPDATE SET label = EXCLUDED.label,
                     latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
                     timezone = EXCLUDED.timezone""",
                (location["location_id"], location["label"], latitude, longitude),
            )
            cursor.execute(
                """SELECT 1 FROM location_periods
                   WHERE starts_at_utc < COALESCE(%s::timestamptz, 'infinity'::timestamptz)
                     AND COALESCE(ends_at_utc, 'infinity'::timestamptz) > %s::timestamptz
                     AND NOT (location_id = %s AND starts_at_utc = %s::timestamptz)
                   LIMIT 1""",
                (values["ends_at_utc"], values["starts_at_utc"], values["location_id"], values["starts_at_utc"]),
            )
            if cursor.fetchone():
                raise ValueError("Location period overlaps an existing period")
            cursor.execute(
                """INSERT INTO location_periods (location_id, starts_at_utc, ends_at_utc)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (location_id, starts_at_utc) DO UPDATE SET ends_at_utc = EXCLUDED.ends_at_utc""",
                (values["location_id"], values["starts_at_utc"], values["ends_at_utc"]),
            )
        if owns_connection:
            connection.commit()
    except Exception:
        if owns_connection:
            connection.rollback()
        raise
    finally:
        if owns_connection:
            connection.close()


def list_location_periods(
    start_utc: datetime, end_utc: datetime, connection: Any = None
) -> list[dict[str, Any]]:
    if start_utc.tzinfo is None or end_utc.tzinfo is None or start_utc >= end_utc:
        raise ValueError("Location query range must be an increasing timezone-aware range")
    owns_connection = connection is None
    connection = connection or connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT lp.location_id, l.label, l.latitude, l.longitude,
                          lp.starts_at_utc, lp.ends_at_utc
                   FROM location_periods lp JOIN locations l USING (location_id)
                   WHERE lp.starts_at_utc < %s AND COALESCE(lp.ends_at_utc, 'infinity'::timestamptz) > %s
                   ORDER BY lp.starts_at_utc""",
                (end_utc, start_utc),
            )
            names = [column.name for column in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        if owns_connection:
            connection.close()
