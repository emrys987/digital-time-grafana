from datetime import datetime, timedelta, timezone
import unittest

from collector.activitywatch import fetch_activitywatch_screen_time
from collector.local_git import parse_git_timestamp_lines
from collector.mac_screen_watcher import (
    ForegroundSessionAggregator,
    categorize_app,
    parse_ioreg_idle_seconds,
    parse_lsappinfo_name,
)


UTC = timezone.utc


class HostCollectorsTests(unittest.TestCase):
    def test_macos_idle_and_app_parsers_ignore_window_metadata(self):
        idle = parse_ioreg_idle_seconds('    "HIDIdleTime" = 4500000000\n')
        self.assertAlmostEqual(idle, 4.5)
        app = parse_lsappinfo_name('"ASN"=0x0-0x1f01f: "LSDisplayName"="Visual Studio Code"')
        self.assertEqual(app, "Visual Studio Code")
        self.assertEqual(categorize_app("Visual Studio Code"), "development")
        self.assertEqual(categorize_app("Zotero"), "education")

    def test_foreground_aggregator_splits_on_idle_and_sleep_gaps(self):
        agg = ForegroundSessionAggregator(idle_threshold_seconds=120.0, max_gap_seconds=30.0)
        t0 = datetime(2026, 12, 10, 9, 0, 0, tzinfo=UTC)
        agg.observe(t0, "Visual Studio Code", 1.0)
        agg.observe(t0 + timedelta(seconds=15), "Visual Studio Code", 2.0)
        # User goes idle at +30s -> closes VS Code interval [09:00:00, 09:00:30]
        agg.observe(t0 + timedelta(seconds=30), "Visual Studio Code", 180.0)
        # User returns in Terminal at +45s, then Mac sleeps for 10 minutes
        agg.observe(t0 + timedelta(seconds=45), "Terminal", 0.5)
        agg.observe(t0 + timedelta(seconds=55), "Terminal", 1.0)
        agg.observe(t0 + timedelta(minutes=11), "Terminal", 0.5)
        intervals = agg.drain(close_at=t0 + timedelta(minutes=11, seconds=10))

        self.assertEqual(len(intervals), 3)
        self.assertEqual(intervals[0]["application"], "Visual Studio Code")
        self.assertEqual(intervals[0]["start"], "2026-12-10T09:00:00+00:00")
        self.assertEqual(intervals[0]["end"], "2026-12-10T09:00:30+00:00")
        # Sleep gap must NOT be counted inside Terminal's active duration:
        self.assertEqual(intervals[1]["start"], "2026-12-10T09:00:45+00:00")
        self.assertEqual(intervals[1]["end"], "2026-12-10T09:00:55+00:00")
        self.assertEqual(intervals[2]["start"], "2026-12-10T09:11:00+00:00")
        self.assertEqual(intervals[2]["end"], "2026-12-10T09:11:10+00:00")

    def test_activitywatch_intersects_not_afk_and_drops_window_titles(self):
        def requester(url, **kwargs):
            if url.endswith("/api/0/buckets/"):
                return {
                    "aw-watcher-window_mac": {"id": "aw-watcher-window_mac"},
                    "aw-watcher-afk_mac": {"id": "aw-watcher-afk_mac"},
                }
            if "aw-watcher-afk_mac" in url:
                return [
                    {"timestamp": "2026-12-10T10:00:00Z", "duration": 600, "data": {"status": "not-afk"}},
                    {"timestamp": "2026-12-10T10:10:00Z", "duration": 600, "data": {"status": "afk"}},
                ]
            return [
                {
                    "timestamp": "2026-12-10T10:05:00Z",
                    "duration": 600,
                    "data": {"app": "Cursor", "title": "PRIVATE_BANK_STATEMENT.pdf"},
                }
            ]

        result = fetch_activitywatch_screen_time(
            datetime(2026, 12, 10, 10, 0, tzinfo=UTC),
            datetime(2026, 12, 10, 11, 0, tzinfo=UTC),
            requester=requester,
        )
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["records"]), 1)
        row = result["records"][0]
        # Window was 10:05..10:15, but user was not-afk only 10:00..10:10 -> active overlap is 300s
        self.assertEqual(row["duration_seconds"], 300)
        self.assertEqual(row["application_name"], "Cursor")
        self.assertNotIn("PRIVATE_BANK_STATEMENT", repr(row))

    def test_local_git_parser_hashes_commit_ids_and_filters_bounds(self):
        raw = "a1b2c3d4e5f6\t2026-09-15T11:30:00+03:00\n998877665544\t2024-01-01T00:00:00Z\n"
        rows = parse_git_timestamp_lines(
            raw,
            "course-project",
            datetime(2026, 9, 1, tzinfo=UTC),
            datetime(2026, 12, 17, tzinfo=UTC),
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "local_git")
        self.assertEqual(rows[0]["repository"], "course-project")
        self.assertEqual(rows[0]["occurred_at_utc"], "2026-09-15T08:30:00+00:00")
        self.assertNotIn("a1b2c3d4e5f6", rows[0]["source_record_id"])


if __name__ == "__main__":
    unittest.main()
