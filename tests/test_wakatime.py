import base64
from datetime import datetime, timezone
import json
import unittest
from urllib.parse import parse_qs, urlparse

from collector.wakatime import fetch_wakatime_durations, normalize_wakatime_duration


UTC = timezone.utc


class FakeResponse:
    headers = {}

    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class WakaTimeAdapterTests(unittest.TestCase):
    def test_normalizes_editor_interval_and_discards_private_entities(self):
        row = normalize_wakatime_duration(
            {
                "time": 1764583200.0,  # 2025-12-01T10:00:00Z
                "duration": 1800.0,
                "editor": "VS Code",
                "project": "secret-project-name",
                "entity": "/Users/example/secret/file.py",
                "branch": "private-branch",
            }
        )
        self.assertIsNotNone(row)
        self.assertEqual(row["source"], "wakatime")
        self.assertEqual(row["event_type"], "coding_interval")
        self.assertEqual(row["application_name"], "VS Code")
        self.assertEqual(row["app_category"], "development")
        self.assertEqual(row["duration_seconds"], 1800)
        self.assertNotIn("secret", repr(row))
        self.assertNotIn("private-branch", repr(row))

    def test_queries_istanbul_calendar_days_and_clips_to_utc_range(self):
        calls = []

        def opener(request, timeout):
            calls.append((request.full_url, dict(request.header_items())))
            query = parse_qs(urlparse(request.full_url).query)
            if query["date"] == ["2026-12-01"]:
                rows = [
                    {
                        "time": datetime(2026, 12, 1, 20, 30, tzinfo=UTC).timestamp(),
                        "duration": 1800,
                        "editor": "Cursor",
                    }
                ]
            else:
                rows = [
                    {
                        "time": datetime(2026, 12, 2, 0, 30, tzinfo=UTC).timestamp(),
                        "duration": 3600,
                        "editor": "VS Code",
                    }
                ]
            return FakeResponse(
                {"data": rows}
            )

        result = fetch_wakatime_durations(
            "waka_sec_synthetic",
            datetime(2026, 12, 1, 20, 45, tzinfo=UTC),
            datetime(2026, 12, 2, 1, 0, tzinfo=UTC),
            opener=opener,
            sleep=lambda _: None,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["records"]), 2)
        self.assertEqual(len(calls), 2)
        first_url, headers = calls[0]
        second_url = calls[1][0]
        self.assertNotIn("waka_sec_synthetic", first_url)
        self.assertEqual(parse_qs(urlparse(first_url).query)["date"], ["2026-12-01"])
        self.assertEqual(parse_qs(urlparse(second_url).query)["date"], ["2026-12-02"])
        for url, _ in calls:
            params = parse_qs(urlparse(url).query)
            self.assertEqual(params["slice_by"], ["editor"])
            self.assertEqual(params["timezone"], ["Europe/Istanbul"])
        expected_auth = "Basic " + base64.b64encode(b"waka_sec_synthetic").decode("ascii")
        self.assertEqual(headers.get("Authorization"), expected_auth)
        self.assertEqual(result["records"][0]["start_utc"], "2026-12-01T20:45:00+00:00")
        self.assertEqual(result["records"][0]["end_utc"], "2026-12-01T21:00:00+00:00")
        self.assertEqual(result["records"][0]["duration_seconds"], 900)
        self.assertEqual(result["records"][1]["start_utc"], "2026-12-02T00:30:00+00:00")
        self.assertEqual(result["records"][1]["end_utc"], "2026-12-02T01:00:00+00:00")
        self.assertEqual(result["records"][1]["duration_seconds"], 1800)

    def test_rejects_insecure_non_loopback_base_url(self):
        with self.assertRaises(ValueError):
            fetch_wakatime_durations(
                "waka_sec_synthetic",
                datetime(2026, 12, 1, 0, 0, tzinfo=UTC),
                datetime(2026, 12, 2, 0, 0, tzinfo=UTC),
                base_url="http://evil.example.com/api/v1",
            )


if __name__ == "__main__":
    unittest.main()
