import unittest

from collector.scheduler import configured_sources, weather_status_for_coverage


class SchedulerConfigurationTests(unittest.TestCase):
    def test_weather_status_reflects_historical_and_forecast_coverage(self):
        self.assertEqual(weather_status_for_coverage(True, True), "complete")
        self.assertEqual(weather_status_for_coverage(False, True), "partial")
        self.assertEqual(weather_status_for_coverage(False, False), "pending")

    def test_missing_credentials_disable_network_sources(self):
        configured = configured_sources({})
        self.assertEqual(
            configured,
            {
                "github": False,
                "weather": False,
                "spotify": False,
                "wakatime": False,
                "listenbrainz": False,
                "google_calendar": False,
            },
        )

    def test_each_source_requires_its_own_configuration(self):
        configured = configured_sources(
            {
                "GITHUB_USERNAME": "example-user",
                "GITHUB_TOKEN": "token",
                "WEATHER_LOCATION_LABEL": "Sample location",
                "WEATHER_LATITUDE": "10.0",
                "WEATHER_LONGITUDE": "20.0",
                "SPOTIFY_CLIENT_ID": "client-id",
                "SPOTIFY_REFRESH_TOKEN": "refresh-token",
                "WAKATIME_API_KEY": "waka-key",
                "LISTENBRAINZ_USERNAME": "example-listener",
                "GOOGLE_CLIENT_ID": "g-client",
                "GOOGLE_CLIENT_SECRET": "g-secret",
                "GOOGLE_REFRESH_TOKEN": "g-refresh",
            }
        )
        self.assertEqual(
            configured,
            {
                "github": True,
                "weather": True,
                "spotify": True,
                "wakatime": True,
                "listenbrainz": True,
                "google_calendar": True,
            },
        )

    def test_spotify_and_google_require_full_oauth_tuples(self):
        self.assertFalse(configured_sources({"SPOTIFY_CLIENT_ID": "client-id"})["spotify"])
        self.assertFalse(configured_sources({"GOOGLE_CLIENT_ID": "g-client", "GOOGLE_CLIENT_SECRET": "g-sec"})["google_calendar"])


if __name__ == "__main__":
    unittest.main()
