from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest

from collector.macos_screentime import (
    APPLE_EPOCH_OFFSET,
    humanize_bundle_id,
    read_knowledge_screentime_intervals,
)


UTC = timezone.utc


class MacOSScreenTimeTests(unittest.TestCase):
    def test_reads_app_and_web_domains_from_synthetic_knowledge_db_without_full_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "knowledgeC.db"
            conn = sqlite3.connect(db_file)
            conn.executescript(
                """
                CREATE TABLE ZSTRUCTUREDMETADATA (
                    Z_PK INTEGER PRIMARY KEY,
                    Z_DKDIGITALHEALTHMETADATAKEY__WEBDOMAIN TEXT,
                    Z_DKDIGITALHEALTHMETADATAKEY__WEBPAGEURL TEXT
                );
                CREATE TABLE ZOBJECT (
                    Z_PK INTEGER PRIMARY KEY,
                    ZSTREAMNAME TEXT,
                    ZVALUESTRING TEXT,
                    ZSTARTDATE REAL,
                    ZENDDATE REAL,
                    ZSTRUCTUREDMETADATA INTEGER
                );
                """
            )
            t0 = datetime(2026, 12, 15, 10, 0, 0, tzinfo=UTC).timestamp() - APPLE_EPOCH_OFFSET
            t1 = datetime(2026, 12, 15, 10, 30, 0, tzinfo=UTC).timestamp() - APPLE_EPOCH_OFFSET
            conn.execute(
                "INSERT INTO ZSTRUCTUREDMETADATA VALUES (1, 'www.youtube.com', 'https://www.youtube.com/watch?v=SECRET_VIDEO_ID')"
            )
            conn.execute(
                "INSERT INTO ZOBJECT VALUES (10, '/app/usage', 'com.apple.Safari', ?, ?, NULL)",
                (t0, t1),
            )
            conn.execute(
                "INSERT INTO ZOBJECT VALUES (11, '/app/webUsage', 'com.apple.Safari', ?, ?, 1)",
                (t0, t1),
            )
            conn.commit()
            conn.close()

            result = read_knowledge_screentime_intervals(
                datetime(2026, 12, 15, 0, 0, tzinfo=UTC),
                datetime(2026, 12, 16, 0, 0, tzinfo=UTC),
                db_path=db_file,
                bundle_map={"com.apple.safari": "Safari"},
            )
            intervals = result["intervals"]
            self.assertEqual(len(intervals), 2)
            self.assertEqual(intervals[0]["application"], "Safari")
            self.assertEqual(intervals[0]["usage_kind"], "app")
            self.assertEqual(intervals[1]["application"], "youtube.com")
            self.assertEqual(intervals[1]["category"], "entertainment")
            self.assertEqual(intervals[1]["usage_kind"], "website")
            self.assertNotIn("SECRET_VIDEO_ID", repr(result))

    def test_humanizes_known_and_unknown_bundle_ids(self):
        self.assertEqual(humanize_bundle_id("com.google.antigravity"), "Antigravity")
        self.assertEqual(humanize_bundle_id("org.example.my-cool-tool", {}), "My cool tool")


if __name__ == "__main__":
    unittest.main()
