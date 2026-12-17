from datetime import datetime, timezone
import unittest

from collector.listenbrainz import fetch_listenbrainz_listens, normalize_listenbrainz_listen
from collector.spotify import normalize_recently_played_item


UTC = timezone.utc


class ListenBrainzAdapterTests(unittest.TestCase):
    def test_spotify_backed_listen_uses_identical_record_id_as_spotify_api(self):
        played_epoch = int(datetime(2026, 12, 10, 18, 30, 0, tzinfo=UTC).timestamp())
        lb_row = normalize_listenbrainz_listen(
            {
                "listened_at": played_epoch,
                "track_metadata": {
                    "artist_name": "Mor ve Ötesi",
                    "track_name": "Bir Derdim Var",
                    "additional_info": {
                        "spotify_id": "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT",
                        "duration_ms": 214000,
                    },
                },
            }
        )
        sp_row = normalize_recently_played_item(
            {
                "played_at": "2026-12-10T18:30:00Z",
                "track": {
                    "uri": "spotify:track:4cOdK2wGLETKBW3PvgPWqT",
                    "name": "Bir Derdim Var",
                    "artists": [{"name": "Mor ve Ötesi"}],
                },
            }
        )
        self.assertEqual(lb_row["source_record_id"], sp_row["source_record_id"])
        # Track catalog duration must never be fabricated into listened_ms.
        self.assertIsNone(lb_row["listened_ms"])

    def test_paginates_backward_and_keeps_token_in_header(self):
        calls = []
        base_ts = int(datetime(2026, 12, 10, 20, 0, tzinfo=UTC).timestamp())
        page_one = [
            {
                "listened_at": base_ts - index * 60,
                "track_metadata": {"artist_name": "Artist A", "track_name": f"Track {index}"},
            }
            for index in range(100)
        ]
        page_two = [
            {
                "listened_at": base_ts - 101 * 60,
                "track_metadata": {"artist_name": "Artist B", "track_name": "Older Track"},
            }
        ]

        def requester(url, *, headers=None, **kwargs):
            calls.append((url, headers or {}))
            items = page_one if len(calls) == 1 else page_two
            return {"payload": {"listens": items}}

        result = fetch_listenbrainz_listens(
            "synthetic-listener",
            datetime(2026, 12, 10, 15, 0, tzinfo=UTC),
            datetime(2026, 12, 10, 21, 0, tzinfo=UTC),
            token="lb-secret-token",
            requester=requester,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["records"]), 101)
        self.assertEqual(len(calls), 2)
        for url, headers in calls:
            self.assertNotIn("lb-secret-token", url)
            self.assertEqual(headers.get("Authorization"), "Token lb-secret-token")


if __name__ == "__main__":
    unittest.main()
