"""Authenticated loopback-only ingestion API for non-API desktop and browser sources.

Listens on 127.0.0.1:8092 by default. Accepts allow-listed metadata batches from:
- /v1/screen-time   (local macOS foreground app watcher / ActivityWatch bridge)
- /v1/browser-focus (local browser extension: bare domain + category duration only)
- /v1/git-commits   (local git repository timestamp scanner: no commit messages)

Tokens are verified from the ``Authorization: Bearer`` header in constant time and
are rejected if passed in URL query strings. Request bodies and timestamps are never logged.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from collector.normalize import normalize_screen_time


UTC = timezone.utc
MAX_BODY_BYTES = 262_144
MAX_BATCH_ITEMS = 500
ALLOWED_CATEGORIES = frozenset(
    {
        "development",
        "education",
        "communication",
        "social_media",
        "entertainment",
        "productivity",
        "utilities",
        "uncategorized",
    }
)
DEFAULT_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
_BARE_DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_SECRET_QUERY_KEYS = frozenset({"token", "api_key", "apikey", "access_token", "key", "secret", "auth"})

EventStorer = Callable[[list[dict[str, Any]], str], int]
StatusStorer = Callable[..., None]


def allowed_ingest_origins(raw: str | None) -> frozenset[str]:
    values = [item.strip().rstrip("/") for item in (raw or "").split(",") if item.strip()]
    return frozenset(values or DEFAULT_ORIGINS)


def _match_origin(origin_header: str | None, configured: frozenset[str]) -> str | None:
    if not origin_header:
        return None
    cleaned = origin_header.strip().rstrip("/")
    if cleaned in configured:
        return cleaned
    if cleaned.startswith(("chrome-extension://", "moz-extension://")) and "/" not in cleaned.split("://", 1)[1]:
        return cleaned
    return None


def _parse_utc(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be an ISO-8601 timestamp string")
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a timezone offset")
    return parsed.astimezone(UTC)


def _validate_dataset_kind(payload: dict[str, Any]) -> str:
    kind = payload.get("dataset_kind", "personal")
    if kind not in {"personal", "synthetic"}:
        raise ValueError("dataset_kind must be personal or synthetic")
    return kind


def normalize_screen_time_batch(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None, str | None]:
    items = payload.get("intervals")
    if not isinstance(items, list) or not (1 <= len(items) <= MAX_BATCH_ITEMS):
        raise ValueError(f"intervals must be a list of 1 to {MAX_BATCH_ITEMS} items")
    records: list[dict[str, Any]] = []
    starts: list[datetime] = []
    ends: list[datetime] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ValueError("Each screen-time item must be an object")
        app = raw.get("application")
        if not isinstance(app, str) or not app.strip():
            raise ValueError("Screen-time item requires a non-empty application name")
        start_dt = _parse_utc(raw.get("start"), "start")
        end_dt = _parse_utc(raw.get("end"), "end")
        if start_dt >= end_dt:
            raise ValueError("Screen-time start must be before end")
        category = str(raw.get("category") or "uncategorized").strip().lower()
        if category not in ALLOWED_CATEGORIES:
            category = "uncategorized"
        duration = int(round((end_dt - start_dt).total_seconds()))
        if duration <= 0:
            continue
        os_name = str(raw.get("operating_system") or "macOS").strip()[:32]
        row = normalize_screen_time(
            {
                "id": raw.get("id"),
                "date": start_dt.date().isoformat(),
                "application": app.strip()[:120],
                "category": category,
                "operating_system": os_name,
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
                "duration_seconds": duration,
            },
            "local_log",
        )
        kind_tag = raw.get("usage_kind")
        if kind_tag == "website":
            row["source"] = "screen_time_web"
            row["source_record_id"] = "screen-web:" + row["source_record_id"].split(":", 1)[1]
        records.append(row)
        starts.append(start_dt)
        ends.append(end_dt)

    cov_start = _parse_utc(payload["coverage_start_utc"], "coverage_start_utc") if payload.get("coverage_start_utc") else (min(starts) if starts else None)
    cov_end = _parse_utc(payload["coverage_end_utc"], "coverage_end_utc") if payload.get("coverage_end_utc") else (max(ends) if ends else None)
    if cov_start and cov_end and cov_start >= cov_end:
        raise ValueError("coverage_start_utc must be before coverage_end_utc")
    return (
        records,
        cov_start.isoformat() if cov_start else None,
        cov_end.isoformat() if cov_end else None,
    )


def validate_bare_domain(raw_domain: Any) -> str:
    """Accept only bare hostnames (e.g. moodle.bogazici.edu.tr); reject full URLs/paths/queries."""
    if not isinstance(raw_domain, str) or not raw_domain.strip():
        raise ValueError("domain is required")
    candidate = raw_domain.strip().lower().rstrip(".")
    if "://" in candidate or "/" in candidate or "?" in candidate or "#" in candidate or "@" in candidate or ":" in candidate:
        raise ValueError("browser-focus accepts bare hostnames only, never full URLs, ports, or query strings")
    if candidate.startswith("www."):
        candidate = candidate[4:]
    if not _BARE_DOMAIN_RE.match(candidate):
        raise ValueError("domain is not a valid hostname")
    return candidate


def normalize_browser_focus_batch(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None, str | None]:
    items = payload.get("sessions")
    if not isinstance(items, list) or not (1 <= len(items) <= MAX_BATCH_ITEMS):
        raise ValueError(f"sessions must be a list of 1 to {MAX_BATCH_ITEMS} items")
    records: list[dict[str, Any]] = []
    starts: list[datetime] = []
    ends: list[datetime] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ValueError("Each browser-focus session must be an object")
        if any(forbidden in raw for forbidden in ("url", "href", "path", "query", "title", "page_title")):
            raise ValueError("browser-focus rejects raw URL and page title fields")
        domain = validate_bare_domain(raw.get("domain"))
        start_dt = _parse_utc(raw.get("start"), "start")
        end_dt = _parse_utc(raw.get("end"), "end")
        if start_dt >= end_dt:
            raise ValueError("browser-focus start must be before end")
        duration = int(round((end_dt - start_dt).total_seconds()))
        if duration <= 0:
            continue
        category = str(raw.get("category") or "uncategorized").strip().lower()
        if category not in ALLOWED_CATEGORIES:
            category = "uncategorized"
        browser = str(raw.get("browser") or "Browser").strip()[:32]
        identity = f"{domain}\0{browser}\0{start_dt.isoformat()}\0{end_dt.isoformat()}"
        record_id = "browser-focus:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        records.append(
            {
                "source": "browser_focus",
                "source_record_id": record_id,
                "event_type": "domain_focus",
                "occurred_at_utc": start_dt.isoformat(),
                "timestamp_precision": "interval",
                "source_timezone": "UTC",
                "source_method": "local_log",
                "application_name": domain,
                "app_category": category,
                "operating_system": browser,
                "start_utc": start_dt.isoformat(),
                "end_utc": end_dt.isoformat(),
                "duration_seconds": duration,
            }
        )
        starts.append(start_dt)
        ends.append(end_dt)

    cov_start = min(starts).isoformat() if starts else None
    cov_end = max(ends).isoformat() if ends else None
    return records, cov_start, cov_end


def normalize_git_commits_batch(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None, str | None]:
    items = payload.get("commits")
    if not isinstance(items, list) or not (1 <= len(items) <= MAX_BATCH_ITEMS):
        raise ValueError(f"commits must be a list of 1 to {MAX_BATCH_ITEMS} items")
    records: list[dict[str, Any]] = []
    timestamps: list[datetime] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ValueError("Each commit item must be an object")
        if any(forbidden in raw for forbidden in ("message", "subject", "body", "diff", "author_email")):
            raise ValueError("git-commits rejects commit messages, diffs, and author emails")
        repo = raw.get("repository") or raw.get("repo")
        commit_hash = raw.get("commit_hash") or raw.get("sha")
        if not isinstance(repo, str) or not repo.strip():
            raise ValueError("git-commits item requires repository label")
        if not isinstance(commit_hash, str) or len(commit_hash.strip()) < 7:
            raise ValueError("git-commits item requires commit_hash")
        authored = _parse_utc(raw.get("authored_at") or raw.get("occurred_at_utc"), "authored_at")
        digest = hashlib.sha256(f"{repo.strip()}\0{commit_hash.strip()}".encode("utf-8")).hexdigest()
        records.append(
            {
                "source": "local_git",
                "source_record_id": f"local-git:{digest}",
                "event_type": "commit_authored",
                "occurred_at_utc": authored.isoformat(),
                "timestamp_precision": "second",
                "source_timezone": "UTC",
                "source_method": "local_log",
                "repository": repo.strip()[:120],
                "quantity": 1,
                "unit": "commit",
            }
        )
        timestamps.append(authored)

    cov_start = min(timestamps).isoformat() if timestamps else None
    cov_end = max(timestamps).isoformat() if timestamps else None
    return records, cov_start, cov_end


def _verify_bearer(auth_header: str | None, expected_token: str) -> bool:
    if not expected_token:
        return False
    if not auth_header or not auth_header.startswith("Bearer "):
        return False
    provided = auth_header[7:].strip()
    if not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected_token.encode("utf-8"))


def dispatch_ingest_request(
    method: str,
    raw_path: str,
    headers: dict[str, str],
    raw_body: bytes,
    *,
    expected_token: str,
    origins: frozenset[str],
    store_events: EventStorer,
    store_status: StatusStorer,
) -> tuple[int, dict[str, str], dict[str, Any] | None]:
    """Pure HTTP routing core so authentication and validation can be unit-tested without sockets."""
    lower_headers = {k.lower(): v for k, v in headers.items()}
    matched_origin = _match_origin(lower_headers.get("origin"), origins)
    cors_headers: dict[str, str] = {}
    if matched_origin:
        cors_headers["Access-Control-Allow-Origin"] = matched_origin
        cors_headers["Vary"] = "Origin"

    parsed_url = urlsplit(raw_path)
    query_params = parse_qs(parsed_url.query)
    if any(key.lower() in _SECRET_QUERY_KEYS for key in query_params):
        return 400, cors_headers, {"error": "credentials must never be passed in URL query parameters"}

    if method == "OPTIONS":
        if parsed_url.path.startswith("/v1/") and matched_origin:
            preflight = {
                **cors_headers,
                "Access-Control-Allow-Methods": "GET, POST",
                "Access-Control-Allow-Headers": "Authorization, Content-Type",
                "Access-Control-Max-Age": "600",
            }
            return 204, preflight, None
        return 403, {}, {"error": "origin not allowed"}

    if method == "GET" and parsed_url.path == "/health":
        return 200, cors_headers, {"status": "ok", "service": "ingest"}

    if method != "POST" or parsed_url.path not in {
        "/v1/screen-time",
        "/v1/browser-focus",
        "/v1/git-commits",
    }:
        return 404, cors_headers, {"error": "not found"}

    if lower_headers.get("origin") and matched_origin is None:
        return 403, {}, {"error": "origin not allowed"}

    if not _verify_bearer(lower_headers.get("authorization"), expected_token):
        return 401, cors_headers, {"error": "unauthorized"}

    content_type = lower_headers.get("content-type") or ""
    if not content_type.startswith("application/json"):
        return 415, cors_headers, {"error": "use application/json"}

    if not raw_body or len(raw_body) > MAX_BODY_BYTES:
        return 400, cors_headers, {"error": "invalid body size"}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        dataset_kind = _validate_dataset_kind(payload)

        if parsed_url.path == "/v1/screen-time":
            records, cov_start, cov_end = normalize_screen_time_batch(payload)
            source_name, coverage_key = "screen_time", "local_watcher"
            detail = f"Ingested {len(records)} foreground app interval(s) via local ingestion API."
        elif parsed_url.path == "/v1/browser-focus":
            records, cov_start, cov_end = normalize_browser_focus_batch(payload)
            source_name, coverage_key = "browser_focus", "extension"
            detail = f"Ingested {len(records)} domain-only browser focus interval(s)."
        else:
            records, cov_start, cov_end = normalize_git_commits_batch(payload)
            source_name, coverage_key = "local_git", "repositories"
            detail = f"Ingested {len(records)} local git commit timestamp(s); messages omitted."
            if cov_start and cov_end and cov_start == cov_end:
                cov_end = None
                cov_start = None
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return 400, cors_headers, {"error": str(exc)}

    try:
        stored = store_events(records, dataset_kind)
        status_kwargs: dict[str, Any] = {
            "dataset_kind": dataset_kind,
            "coverage_key": coverage_key,
            "detail": detail,
        }
        if cov_start and cov_end and cov_start < cov_end:
            status_kwargs["coverage_start_utc"] = cov_start
            status_kwargs["coverage_end_utc"] = cov_end
        store_status(source_name, "partial", **status_kwargs)
    except Exception:  # noqa: BLE001 - never leak DB URLs or internal driver details
        return 503, cors_headers, {"error": "database unavailable"}

    return 201, cors_headers, {"source": source_name, "stored": stored, "dataset_kind": dataset_kind}


def make_ingest_handler(
    expected_token: str,
    origins: frozenset[str],
    store_events: EventStorer,
    store_status: StatusStorer,
) -> type[BaseHTTPRequestHandler]:
    class IngestHandler(BaseHTTPRequestHandler):
        server_version = "digital-time-ingest"
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # suppress personal activity timestamps in HTTP logs

        def _handle(self, method: str) -> None:
            raw_body = b""
            if method == "POST":
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if 0 < length <= MAX_BODY_BYTES:
                    raw_body = self.rfile.read(length)
                elif length > MAX_BODY_BYTES:
                    raw_body = b"x" * (MAX_BODY_BYTES + 1)
            status, extra_headers, body = dispatch_ingest_request(
                method,
                self.path,
                dict(self.headers.items()),
                raw_body,
                expected_token=expected_token,
                origins=origins,
                store_events=store_events,
                store_status=store_status,
            )
            encoded = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
            self.send_response(status)
            for key, value in extra_headers.items():
                self.send_header(key, value)
            if body is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            if encoded:
                self.wfile.write(encoded)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._handle("OPTIONS")

        def do_GET(self) -> None:  # noqa: N802
            self._handle("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._handle("POST")

    return IngestHandler


def serve_ingest(
    host: str = "127.0.0.1",
    port: int = 8092,
    *,
    token: str | None = None,
    store_events: EventStorer | None = None,
    store_status: StatusStorer | None = None,
) -> None:
    expected = (token if token is not None else os.environ.get("LOCAL_INGEST_TOKEN", "")).strip()
    if len(expected) < 16:
        raise ValueError("Set LOCAL_INGEST_TOKEN (at least 16 characters) before starting ingest-api")
    if store_events is None or store_status is None:
        from collector.storage import upsert_activity_events, upsert_source_status

        def default_events(records: list[dict[str, Any]], dataset_kind: str) -> int:
            return upsert_activity_events(records, dataset_kind=dataset_kind)

        store_events = store_events or default_events
        store_status = store_status or upsert_source_status

    origins = allowed_ingest_origins(os.environ.get("INGEST_ALLOWED_ORIGINS"))
    server = ThreadingHTTPServer((host, port), make_ingest_handler(expected, origins, store_events, store_status))
    server.daemon_threads = True
    print(json.dumps({"service": "ingest", "host": host, "port": port}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
