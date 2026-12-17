"""Local git repository commit-timestamp scanner (omits commit messages, emails, and diffs)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import subprocess
from typing import Any, Callable


UTC = timezone.utc


def parse_git_timestamp_lines(
    text: str,
    repo_label: str,
    start_utc: datetime,
    end_utc: datetime,
) -> list[dict[str, Any]]:
    """Parse `<sha>\\t<iso8601>` lines into allow-listed local_git activity rows."""
    label = repo_label.strip()
    if not label:
        raise ValueError("repo_label is required")
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("Git scan range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("Git scan start must be before end")

    by_id: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        parts = line.strip().split("\t")
        if len(parts) != 2:
            continue
        commit_sha, authored_raw = parts[0].strip(), parts[1].strip()
        if len(commit_sha) < 7 or not authored_raw:
            continue
        try:
            parsed = datetime.fromisoformat(authored_raw.replace("Z", "+00:00"))
        except ValueError:
            continue
        if parsed.tzinfo is None:
            continue
        authored_utc = parsed.astimezone(UTC)
        if not (start <= authored_utc < end):
            continue
        digest = hashlib.sha256(f"{label}\0{commit_sha}".encode("utf-8")).hexdigest()
        record_id = f"local-git:{digest}"
        by_id[record_id] = {
            "source": "local_git",
            "source_record_id": record_id,
            "event_type": "commit_authored",
            "occurred_at_utc": authored_utc.isoformat(),
            "timestamp_precision": "second",
            "source_timezone": "UTC",
            "source_method": "local_log",
            "repository": label[:120],
            "quantity": 1,
            "unit": "commit",
        }
    return sorted(by_id.values(), key=lambda row: row["occurred_at_utc"])


def scan_local_git_repos(
    repo_paths: list[str | Path],
    start_utc: datetime,
    end_utc: datetime,
    *,
    author: str = "",
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, Any]:
    """Run `git log` requesting ONLY `%H` and `%aI` (messages are never emitted by git)."""
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("Git scan range must use timezone-aware datetimes")
    start = start_utc.astimezone(UTC)
    end = end_utc.astimezone(UTC)
    if start >= end:
        raise ValueError("Git scan start must be before end")

    records: dict[str, dict[str, Any]] = {}
    scanned_repos = 0
    for raw_path in repo_paths:
        repo_dir = Path(raw_path).expanduser().resolve()
        if not repo_dir.is_dir():
            continue
        cmd = [
            "git",
            "-C",
            str(repo_dir),
            "log",
            "--all",
            f"--since={start.isoformat()}",
            f"--until={end.isoformat()}",
            "--format=%H%x09%aI",
        ]
        if author.strip():
            cmd.append(f"--author={author.strip()}")
        completed = runner(cmd, capture_output=True, text=True, timeout=15, check=False)
        if completed.returncode != 0:
            continue
        scanned_repos += 1
        for row in parse_git_timestamp_lines(completed.stdout, repo_dir.name, start, end):
            records[row["source_record_id"]] = row

    if scanned_repos == 0:
        return {
            "records": [],
            "status": "pending",
            "coverage_start_utc": None,
            "coverage_end_utc": None,
            "detail": "No readable local git repositories were scanned.",
        }
    return {
        "records": sorted(records.values(), key=lambda row: row["occurred_at_utc"]),
        "status": "partial",
        "coverage_start_utc": start.isoformat(),
        "coverage_end_utc": end.isoformat(),
        "detail": f"Scanned {scanned_repos} local git repository folder(s); {len(records)} commit timestamp(s) captured without messages.",
    }
