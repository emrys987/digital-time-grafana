"""Read-only macOS Screen Time (`knowledgeC.db`) adapter.

Reads Apple's local Screen Time SQLite database (`~/Library/Application Support/Knowledge/knowledgeC.db`)
by copying the database + WAL files into an ephemeral `0700` temporary directory and opening
the snapshot in read-only SQLite URI mode (`?mode=ro`).

- `/app/usage` rows map bundle identifiers to clean app display names (`source = 'screen_time'`).
- `/app/webUsage` rows extract ONLY the bare domain (`Z_DKDIGITALHEALTHMETADATAKEY__WEBDOMAIN`)
  into `source = 'screen_time_web'`, never reading full page URLs or titles, and never
  double-counting web domains on top of browser app duration in `hourly_activity`.
- Requires macOS System Settings -> Privacy & Security -> Full Disk Access for the host runner.
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import plistlib
import shutil
import sqlite3
import tempfile
from typing import Any, Callable

from collector.http import request_json
from collector.ingest_api import validate_bare_domain
from collector.mac_screen_watcher import categorize_app


UTC = timezone.utc
# Seconds between Unix epoch (1970-01-01T00:00:00Z) and Apple Core Data epoch (2001-01-01T00:00:00Z).
APPLE_EPOCH_OFFSET = 978_307_200

DEFAULT_KNOWLEDGE_DB = Path.home() / "Library" / "Application Support" / "Knowledge" / "knowledgeC.db"

_KNOWN_BUNDLE_NAMES: dict[str, str] = {
    "com.apple.safari": "Safari",
    "com.apple.preview": "Preview",
    "com.apple.finder": "Finder",
    "com.apple.terminal": "Terminal",
    "com.apple.mail": "Mail",
    "com.apple.mobilemail": "Mail",
    "com.apple.notes": "Notes",
    "com.apple.ical": "Calendar",
    "com.apple.reminders": "Reminders",
    "com.apple.music": "Music",
    "com.apple.podcasts": "Podcasts",
    "com.apple.tv": "TV",
    "com.apple.systempreferences": "System Settings",
    "com.apple.dt.xcode": "Xcode",
    "com.apple.iwork.pages": "Pages",
    "com.apple.iwork.numbers": "Numbers",
    "com.apple.iwork.keynote": "Keynote",
    "com.google.chrome": "Google Chrome",
    "com.google.antigravity": "Antigravity",
    "com.google.drivefs": "Google Drive",
    "com.microsoft.vscode": "Visual Studio Code",
    "com.todesktop.230313mzl4w4u92": "Cursor",
    "com.openai.chat": "ChatGPT",
    "com.anthropic.claudefordesktop": "Claude",
    "com.spotify.client": "Spotify",
    "com.tinyspeck.slackmacgap": "Slack",
    "com.hnc.discord": "Discord",
    "net.whatsapp.whatsapp": "WhatsApp",
    "ru.keepcoder.telegram": "Telegram",
    "us.zoom.xos": "Zoom",
    "md.obsidian": "Obsidian",
    "notion.id": "Notion",
    "com.brave.browser": "Brave",
    "company.thebrowser.browser": "Arc",
    "com.googlecode.iterm2": "iTerm2",
}

_KNOWN_DOMAIN_LABELS: dict[str, tuple[str, str]] = {
    "youtube.com": ("YouTube", "entertainment"),
    "music.youtube.com": ("YouTube Music", "entertainment"),
    "netflix.com": ("Netflix", "entertainment"),
    "open.spotify.com": ("Spotify Web", "entertainment"),
    "twitch.tv": ("Twitch", "entertainment"),
    "chatgpt.com": ("ChatGPT", "productivity"),
    "claude.ai": ("Claude", "productivity"),
    "gemini.google.com": ("Gemini", "productivity"),
    "notebook.google.com": ("notebook.google.com", "education"),
    "notebooklm.google.com": ("NotebookLM", "education"),
    "moodle.bogazici.edu.tr": ("Moodle BOUN", "education"),
    "bogazici.edu.tr": ("Boğaziçi Üniversitesi", "education"),
    "boun.edu.tr": ("BOUN", "education"),
    "scholar.google.com": ("Google Scholar", "education"),
    "arxiv.org": ("arXiv", "education"),
    "drive.google.com": ("Google Drive", "productivity"),
    "docs.google.com": ("Google Docs", "productivity"),
    "mail.google.com": ("Gmail", "communication"),
    "web.whatsapp.com": ("WhatsApp Web", "communication"),
    "github.com": ("GitHub", "development"),
    "gitlab.com": ("GitLab", "development"),
    "stackoverflow.com": ("Stack Overflow", "development"),
    "openrouter.ai": ("OpenRouter", "development"),
    "x.com": ("X", "social_media"),
    "twitter.com": ("X", "social_media"),
    "instagram.com": ("Instagram", "social_media"),
    "reddit.com": ("Reddit", "social_media"),
    "linkedin.com": ("LinkedIn", "social_media"),
}


def discover_installed_bundle_names(app_dirs: tuple[Path, ...] | None = None) -> dict[str, str]:
    """Build a lowercase bundle_id -> display_name lookup from installed macOS .app bundles."""
    mapping = dict(_KNOWN_BUNDLE_NAMES)
    roots = app_dirs if app_dirs is not None else (
        Path("/Applications"),
        Path("/System/Applications"),
        Path("/System/Applications/Utilities"),
        Path.home() / "Applications",
    )
    for root in roots:
        if not root.is_dir():
            continue
        try:
            entries = list(root.glob("*.app"))
        except OSError:
            continue
        for app_bundle in entries:
            plist_path = app_bundle / "Contents" / "Info.plist"
            if not plist_path.is_file():
                continue
            try:
                with plist_path.open("rb") as handle:
                    info = plistlib.load(handle)
                bundle_id = info.get("CFBundleIdentifier")
                label = info.get("CFBundleDisplayName") or info.get("CFBundleName") or app_bundle.stem
                if isinstance(bundle_id, str) and bundle_id.strip() and isinstance(label, str) and label.strip():
                    mapping.setdefault(bundle_id.strip().lower(), label.strip())
            except Exception:  # noqa: BLE001
                continue
    return mapping


def humanize_bundle_id(bundle_id: str, bundle_map: dict[str, str] | None = None) -> str:
    clean = bundle_id.strip()
    lower = clean.lower()
    lookup = bundle_map if bundle_map is not None else _KNOWN_BUNDLE_NAMES
    if lower in lookup:
        return lookup[lower]
    tail = clean.rsplit(".", 1)[-1].replace("-", " ").replace("_", " ").strip()
    if not tail:
        return clean
    return tail[0].upper() + tail[1:] if tail.islower() else tail


def classify_web_domain(raw_domain: str) -> tuple[str, str] | None:
    try:
        bare = validate_bare_domain(raw_domain)
    except ValueError:
        return None
    for suffix, (label, category) in _KNOWN_DOMAIN_LABELS.items():
        if bare == suffix or bare.endswith(f".{suffix}"):
            return bare, category
    return bare, "uncategorized"


def apple_timestamp_to_utc(core_data_seconds: float | int) -> datetime:
    return datetime.fromtimestamp(float(core_data_seconds) + APPLE_EPOCH_OFFSET, tz=UTC)


def read_knowledge_screentime_intervals(
    start_utc: datetime,
    end_utc: datetime,
    *,
    db_path: str | Path = DEFAULT_KNOWLEDGE_DB,
    bundle_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Read `/app/usage` and `/app/webUsage` intervals from a temporary snapshot of knowledgeC.db."""
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("Screen Time range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("Screen Time start must be before end")

    source_db = Path(db_path).expanduser()
    if not source_db.exists():
        raise FileNotFoundError("macOS Screen Time database (knowledgeC.db) was not found on this machine")
    if not os.access(source_db, os.R_OK):
        raise PermissionError(
            "macOS Tam Disk Erişimi (Full Disk Access) gerekli: Sistem Ayarları -> Gizlilik ve Güvenlik -> "
            "Tam Disk Erişimi menüsünden Terminal (veya DigitalTimeBar) uygulamasını etkinleştirin."
        )

    apple_start = start.timestamp() - APPLE_EPOCH_OFFSET
    apple_end = end.timestamp() - APPLE_EPOCH_OFFSET
    resolved_bundles = bundle_map if bundle_map is not None else discover_installed_bundle_names()

    temp_dir = tempfile.mkdtemp(prefix=".dt-knowledge-")
    os.chmod(temp_dir, 0o700)
    try:
        snap_db = Path(temp_dir) / "knowledgeC.db"
        shutil.copy2(source_db, snap_db)
        for suffix in ("-wal", "-shm"):
            companion = Path(str(source_db) + suffix)
            if companion.exists() and os.access(companion, os.R_OK):
                shutil.copy2(companion, Path(str(snap_db) + suffix))

        uri = f"file:{snap_db}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10)
        try:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(ZSTRUCTUREDMETADATA)").fetchall()}
            has_web_domain = "Z_DKDIGITALHEALTHMETADATAKEY__WEBDOMAIN" in cols
            domain_expr = (
                "m.Z_DKDIGITALHEALTHMETADATAKEY__WEBDOMAIN" if has_web_domain else "NULL"
            )
            sql = f"""
                SELECT
                    o.Z_PK,
                    o.ZSTREAMNAME,
                    o.ZVALUESTRING,
                    o.ZSTARTDATE,
                    o.ZENDDATE,
                    {domain_expr}
                FROM ZOBJECT o
                LEFT JOIN ZSTRUCTUREDMETADATA m ON o.ZSTRUCTUREDMETADATA = m.Z_PK
                WHERE o.ZSTREAMNAME IN ('/app/usage', '/app/webUsage')
                  AND o.ZSTARTDATE IS NOT NULL
                  AND o.ZENDDATE IS NOT NULL
                  AND o.ZENDDATE > o.ZSTARTDATE
                  AND o.ZENDDATE > ?
                  AND o.ZSTARTDATE < ?
                ORDER BY o.ZSTARTDATE
            """
            raw_rows = conn.execute(sql, (apple_start, apple_end)).fetchall()
        finally:
            conn.close()
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    intervals: list[dict[str, Any]] = []
    earliest: datetime | None = None
    latest: datetime | None = None
    for pk, stream_name, value_str, raw_start, raw_end, raw_domain in raw_rows:
        if not isinstance(raw_start, (int, float)) or not isinstance(raw_end, (int, float)):
            continue
        seg_start = max(start, apple_timestamp_to_utc(raw_start))
        seg_end = min(end, apple_timestamp_to_utc(raw_end))
        duration = int(round((seg_end - seg_start).total_seconds()))
        if duration <= 0 or seg_start >= seg_end:
            continue

        if stream_name == "/app/usage":
            if not isinstance(value_str, str) or not value_str.strip():
                continue
            app_label = humanize_bundle_id(value_str, resolved_bundles)
            category = categorize_app(app_label)
            intervals.append(
                {
                    "id": f"kdb-app-{pk}-{int(seg_start.timestamp())}",
                    "application": app_label,
                    "category": category,
                    "operating_system": "macOS",
                    "usage_kind": "app",
                    "start": seg_start.isoformat(),
                    "end": seg_end.isoformat(),
                }
            )
            earliest = seg_start if earliest is None else min(earliest, seg_start)
            latest = seg_end if latest is None else max(latest, seg_end)
        elif stream_name == "/app/webUsage":
            domain_candidate = raw_domain if isinstance(raw_domain, str) and raw_domain.strip() else value_str
            if not isinstance(domain_candidate, str) or not domain_candidate.strip():
                continue
            classified = classify_web_domain(domain_candidate)
            if classified is None:
                continue
            bare_domain, web_category = classified
            intervals.append(
                {
                    "id": f"kdb-web-{pk}-{int(seg_start.timestamp())}",
                    "application": bare_domain,
                    "category": web_category,
                    "operating_system": "macOS Web",
                    "usage_kind": "website",
                    "start": seg_start.isoformat(),
                    "end": seg_end.isoformat(),
                }
            )

    return {
        "intervals": intervals,
        "coverage_start_utc": earliest.isoformat() if earliest else None,
        "coverage_end_utc": latest.isoformat() if latest else None,
    }


def push_macos_screentime_to_ingest(
    intervals: list[dict[str, Any]],
    *,
    ingest_url: str,
    ingest_token: str,
    coverage_start_utc: str | None = None,
    coverage_end_utc: str | None = None,
    requester: Callable[..., Any] = request_json,
) -> int:
    """Send knowledgeC.db intervals in bounded 400-item chunks to local ingest-api."""
    if not ingest_token.strip():
        raise ValueError("LOCAL_INGEST_TOKEN is required")
    if not intervals:
        return 0
    total_stored = 0
    endpoint = ingest_url.rstrip("/") + "/v1/screen-time"
    headers = {"Authorization": f"Bearer {ingest_token.strip()}"}
    chunk_size = 150
    for idx in range(0, len(intervals), chunk_size):
        chunk = intervals[idx : idx + chunk_size]
        body: dict[str, Any] = {"intervals": chunk}
        if idx + chunk_size >= len(intervals) and coverage_start_utc and coverage_end_utc and coverage_start_utc < coverage_end_utc:
            body["coverage_start_utc"] = coverage_start_utc
            body["coverage_end_utc"] = coverage_end_utc
        resp = requester(endpoint, method="POST", headers=headers, body=body, timeout=20)
        total_stored += int(resp.get("stored", len(chunk))) if isinstance(resp, dict) else len(chunk)
    return total_stored
