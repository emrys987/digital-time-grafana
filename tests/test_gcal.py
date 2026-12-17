from datetime import datetime, timezone
import unittest

from collector.gcal import fetch_google_calendar_events, normalize_google_calendar_event


UTC = timezone.utc


class GoogleCalendarAdapterTests(unittest.TestCase):
    def test_strips_location_description_and_attendees(self):
        row = normalize_google_calendar_event(
            {
                "id": "evt_101",
                "status": "confirmed",
                "summary": "MIS 233 Lecture",
                "description": "Private Zoom passcode 9999",
                "location": "Private Room 402",
                "attendees": [{"email": "student@example.edu"}],
                "organizer": {"email": "prof@example.edu"},
                "start": {"dateTime": "2026-12-10T10:00:00+03:00", "timeZone": "Europe/Istanbul"},
                "end": {"dateTime": "2026-12-10T11:50:00+03:00", "timeZone": "Europe/Istanbul"},
            }
        )
        self.assertIsNotNone(row)
        self.assertEqual(row["source"], "google_calendar")
        self.assertEqual(row["course_label"], "MIS 233 Lecture")
        self.assertEqual(row["start_utc"], "2026-12-10T07:00:00+00:00")
        self.assertEqual(row["duration_seconds"], 6600)
        serialized = repr(row)
        self.assertNotIn("Zoom", serialized)
        self.assertNotIn("Room 402", serialized)
        self.assertNotIn("example.edu", serialized)

    def test_skips_all_day_and_cancelled_events_and_paginates(self):
        calls = []

        def requester(url, *, headers=None, **kwargs):
            calls.append((url, headers or {}))
            if len(calls) == 1:
                return {
                    "items": [
                        {"id": "all-day", "summary": "Holiday", "start": {"date": "2026-12-10"}, "end": {"date": "2026-12-11"}},
                        {"id": "cancelled-1", "status": "cancelled", "start": {"dateTime": "2026-12-10T08:00:00Z"}, "end": {"dateTime": "2026-12-10T09:00:00Z"}},
                    ],
                    "nextPageToken": "page-2",
                }
            return {
                "items": [
                    {
                        "id": "timed-1",
                        "summary": "Study Block",
                        "start": {"dateTime": "2026-12-10T12:00:00Z"},
                        "end": {"dateTime": "2026-12-10T13:30:00Z"},
                    }
                ]
            }

        result = fetch_google_calendar_events(
            "ya29.synthetic-access",
            datetime(2026, 12, 10, 0, 0, tzinfo=UTC),
            datetime(2026, 12, 11, 0, 0, tzinfo=UTC),
            requester=requester,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(len(calls), 2)
        for url, headers in calls:
            self.assertNotIn("ya29.synthetic-access", url)
            self.assertEqual(headers.get("Authorization"), "Bearer ya29.synthetic-access")


if __name__ == "__main__":
    unittest.main()
