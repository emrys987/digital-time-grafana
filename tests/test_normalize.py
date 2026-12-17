import unittest

from collector.normalize import normalize_screen_time


class NormalizationTests(unittest.TestCase):
    def test_screen_time_without_start_end_preserves_daily_precision(self):
        row = normalize_screen_time(
            {
                "date": "2026-12-01",
                "application": "Example Social",
                "category": "social_media",
                "duration_seconds": 1800,
                "operating_system": "Android",
            },
            source_method="export",
        )
        self.assertIsNone(row["start_utc"])
        self.assertIsNone(row["end_utc"])
        self.assertEqual(row["timestamp_precision"], "day")
        self.assertEqual(row["source_timezone"], "Europe/Istanbul")
        self.assertEqual(row["duration_seconds"], 1800)


if __name__ == "__main__":
    unittest.main()
