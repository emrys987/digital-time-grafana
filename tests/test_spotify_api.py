from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
from urllib.parse import parse_qs, urlparse
import unittest

from collector.spotify import fetch_recently_played, normalize_recently_played_item, refresh_access_token


UTC = timezone.utc


def _item(played_at, track_id="track-1"):
    return {
        "played_at": played_at,
        "track": {
            "id": track_id,
            "uri": f"spotify:track:{track_id}",
            "name": "Example track",
            "duration_ms": 240000,
            "artists": [{"id": "artist-1", "name": "Example Artist"}],
        },
    }


class SpotifyAPIAdapterTests(unittest.TestCase):
    def test_refresh_uses_form_body_and_persists_rotated_refresh_token(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("KEEP=value\nSPOTIFY_REFRESH_TOKEN=old-refresh\n", encoding="utf-8")
            requests = []

            def requester(url, fields, *, headers):
                requests.append((url, fields))
                return {"access_token": "fake-access", "refresh_token": "new-refresh"}

            token = refresh_access_token("client-id", "old-refresh", env_file=env_file, requester=requester)

            self.assertEqual(token, "fake-access")
            self.assertEqual(requests[0][0], "https://accounts.spotify.com/api/token")
            self.assertEqual(requests[0][1]["refresh_token"], "old-refresh")
            self.assertEqual(requests[0][1]["client_id"], "client-id")
            self.assertIn("SPOTIFY_REFRESH_TOKEN=new-refresh", env_file.read_text(encoding="utf-8"))

    def test_normalizes_api_play_without_inventing_listen_duration(self):
        row = normalize_recently_played_item(_item("2026-12-08T10:00:00Z"))

        self.assertEqual(row["played_at_utc"], "2026-12-08T10:00:00+00:00")
        self.assertEqual(row["track_id"], "spotify:track:track-1")
        self.assertEqual(row["artist_id"], "artist-1")
        self.assertEqual(row["artist_name"], "Example Artist")
        self.assertIsNone(row["listened_ms"])
        self.assertEqual(row["track_duration_ms"], 240000)
        self.assertIsNone(row["start_utc"])
        self.assertIsNone(row["end_utc"])

    def test_paginates_past_fifty_item_limit_using_before_cursor(self):
        watermark = datetime(2026, 12, 8, 11, 55, tzinfo=UTC)
        first_page = [
            _item((datetime(2026, 12, 8, 12, 50, tzinfo=UTC) - timedelta(minutes=index)).isoformat(), f"new-{index}")
            for index in range(50)
        ]
        older_page = [
            _item("2026-12-08T12:00:00+00:00", "old-1"),
            _item("2026-12-08T11:54:00+00:00", "old-watermark"),
        ]
        requested = []

        def requester(url, *, headers):
            requested.append((url, headers))
            query = parse_qs(urlparse(url).query)
            return {"items": first_page if "after" in query else older_page}

        result = fetch_recently_played("access-token", watermark, requester=requester)

        self.assertEqual(len(result["records"]), 51)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["coverage_start_utc"], watermark.isoformat())
        self.assertTrue(any("before" in parse_qs(urlparse(url).query) for url, _ in requested))
        self.assertTrue(all(headers["Authorization"] == "Bearer access-token" for _, headers in requested))
        self.assertTrue(all("access-token" not in url for url, _ in requested))

    def test_first_sync_without_watermark_reports_only_returned_recent_window(self):
        requested = []

        def requester(url, *, headers):
            requested.append(url)
            return {"items": [_item("2026-12-08T10:00:00Z")]}

        result = fetch_recently_played("access-token", None, requester=requester)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["coverage_start_utc"], "2026-12-08T10:00:00+00:00")
        self.assertEqual(len(requested), 1)


if __name__ == "__main__":
    unittest.main()
