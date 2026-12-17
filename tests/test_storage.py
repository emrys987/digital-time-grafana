import unittest

from datetime import datetime, timezone

from collector.storage import (
    activity_values,
    artist_genre_values,
    location_period_values,
    music_artist_values,
    music_play_values,
)


class StorageMappingTests(unittest.TestCase):
    def test_rejects_unknown_dataset_kind(self):
        with self.assertRaises(ValueError):
            activity_values({"source": "github"}, dataset_kind="raw")

    def test_location_period_is_normalized_to_utc_and_validated(self):
        row = location_period_values(
            "trip",
            datetime(2026, 12, 1, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 4, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(row["location_id"], "trip")
        self.assertEqual(row["starts_at_utc"], "2026-12-01T00:00:00+00:00")
        self.assertEqual(row["ends_at_utc"], "2026-12-04T00:00:00+00:00")
        with self.assertRaises(ValueError):
            location_period_values(
                "trip",
                datetime(2026, 12, 4, 0, tzinfo=timezone.utc),
                datetime(2026, 12, 1, 0, tzinfo=timezone.utc),
            )

    def test_music_play_values_preserve_unknown_api_duration_and_normalize_utc(self):
        row = music_play_values(
            {
                "source_record_id": "spotify-play:abc",
                "played_at_utc": "2026-12-01T12:00:00+03:00",
                "source_method": "api",
                "track_id": "spotify:track:demo",
                "track_name": "Demo track",
                "artist_key": "name:abc",
                "artist_id": "artist-1",
                "artist_name": "Demo artist",
                "listened_ms": None,
                "start_utc": None,
                "end_utc": None,
            }
        )

        self.assertEqual(row["played_at_utc"], "2026-12-01T09:00:00+00:00")
        self.assertEqual(row["dataset_kind"], "personal")
        self.assertIsNone(row["listened_ms"])
        self.assertIsNone(row["start_utc"])

    def test_music_play_interval_and_genre_match_are_validated(self):
        row = music_play_values(
            {
                "source_record_id": "spotify-play:interval",
                "played_at_utc": "2026-12-01T12:00:00Z",
                "source_method": "export",
                "track_id": "spotify:track:demo",
                "track_name": "Demo track",
                "artist_key": "name:abc",
                "artist_name": "Demo artist",
                "listened_ms": 30000,
                "start_utc": "2026-12-01T11:59:30Z",
                "end_utc": "2026-12-01T12:00:00Z",
            }
        )
        self.assertEqual(row["listened_ms"], 30000)

        match = music_artist_values(
            {"artist_key": "name:abc", "artist_name": "Demo artist", "match_status": "ambiguous"}
        )
        self.assertEqual(match["match_status"], "ambiguous")
        self.assertIsNone(match["musicbrainz_artist_id"])

        genre = artist_genre_values({"artist_key": "name:abc", "genre_name": "indie rock"})
        self.assertEqual(genre["genre_name"], "indie rock")

        with self.assertRaises(ValueError):
            artist_genre_values({"artist_key": "name:abc", "genre_name": " "})


if __name__ == "__main__":
    unittest.main()
