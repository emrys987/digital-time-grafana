"""Daily refresh configuration checks; missing settings never trigger API calls."""

from collections.abc import Mapping


def configured_sources(environ: Mapping[str, str]) -> dict[str, bool]:
    return {
        "github": bool(environ.get("GITHUB_USERNAME") and environ.get("GITHUB_TOKEN")),
        "weather": bool(
            environ.get("WEATHER_LOCATION_LABEL")
            and environ.get("WEATHER_LATITUDE")
            and environ.get("WEATHER_LONGITUDE")
        ),
        "spotify": bool(environ.get("SPOTIFY_CLIENT_ID") and environ.get("SPOTIFY_REFRESH_TOKEN")),
        "wakatime": bool(environ.get("WAKATIME_API_KEY")),
        "listenbrainz": bool(environ.get("LISTENBRAINZ_USERNAME")),
        "google_calendar": bool(
            environ.get("GOOGLE_CLIENT_ID")
            and environ.get("GOOGLE_CLIENT_SECRET")
            and environ.get("GOOGLE_REFRESH_TOKEN")
        ),
    }


def weather_status_for_coverage(historical_coverage: bool, forecast_coverage: bool) -> str:
    """Summarize historical weather coverage without treating forecasts as observations."""
    if historical_coverage:
        return "complete"
    if forecast_coverage:
        return "partial"
    return "pending"
