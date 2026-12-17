import unittest
from datetime import datetime, timedelta, timezone

from collector.github import fetch_github_contribution_calendar, fetch_github_events, normalize_github_event


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        import json

        return json.dumps(self.payload).encode()


class GitHubEventNormalizationTests(unittest.TestCase):
    def test_push_event_keeps_timestamp_and_commit_count_without_commit_text(self):
        event = {
            "id": "987654321",
            "type": "PushEvent",
            "created_at": "2026-12-01T12:34:56Z",
            "repo": {"name": "example-user/private-coursework"},
            "payload": {
                "size": 2,
                "commits": [
                    {"sha": "a1", "message": "private message"},
                    {"sha": "b2", "message": "another private message"},
                ],
            },
        }

        row = normalize_github_event(event)

        self.assertEqual(row["source_record_id"], "github:987654321")
        self.assertEqual(row["event_type"], "commit_push")
        self.assertEqual(row["occurred_at_utc"], "2026-12-01T12:34:56+00:00")
        self.assertEqual(row["repository"], "example-user/private-coursework")
        self.assertEqual(row["quantity"], 2)
        self.assertEqual(row["unit"], "commit")
        self.assertNotIn("private message", repr(row))

    def test_push_with_missing_size_does_not_invent_a_commit_count(self):
        row = normalize_github_event(
            {
                "id": "unknown-size",
                "type": "PushEvent",
                "created_at": "2026-12-01T12:34:56Z",
                "repo": {"name": "example-user/repo"},
                "payload": {},
            }
        )
        self.assertIsNone(row["quantity"])

    def test_maps_pull_request_issue_and_review_activity(self):
        cases = {
            "PullRequestEvent": "pull_request",
            "IssuesEvent": "issue",
            "PullRequestReviewEvent": "code_review",
        }
        for github_type, expected in cases.items():
            with self.subTest(github_type=github_type):
                row = normalize_github_event(
                    {
                        "id": github_type,
                        "type": github_type,
                        "created_at": "2026-12-01T12:00:00Z",
                        "repo": {"name": "example-user/repo"},
                        "payload": {"action": "opened", "pull_request": {"title": "private title"}},
                    }
                )
                self.assertEqual(row["event_type"], expected)
                self.assertNotIn("private title", repr(row))

    def test_ignores_unsupported_event_types(self):
        self.assertIsNone(
            normalize_github_event(
                {
                    "id": "1",
                    "type": "WatchEvent",
                    "created_at": "2026-12-01T12:00:00Z",
                    "repo": {"name": "example-user/repo"},
                    "payload": {},
                }
            )
        )

    def test_fetch_paginates_and_marks_requested_history_beyond_api_window_partial(self):
        now = datetime(2026, 12, 6, tzinfo=timezone.utc)
        page_one = [
            {
                "id": str(index),
                "type": "WatchEvent",
                "created_at": (now - timedelta(hours=index)).isoformat(),
                "repo": {"name": "example-user/repo"},
                "payload": {},
            }
            for index in range(100)
        ]
        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            return FakeResponse(page_one if request.full_url.endswith("page=1") else [])

        result = fetch_github_events(
            "example-user",
            "synthetic-token",
            datetime(2026, 9, 1, tzinfo=timezone.utc),
            now,
            now=now,
            opener=opener,
            sleep=lambda _: None,
        )

        self.assertEqual(len(calls), 2)
        self.assertNotIn("synthetic-token", calls[0])
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["coverage_start_utc"], (now - timedelta(days=30)).isoformat())
        self.assertIn("30-day", result["detail"])
        self.assertEqual(result["records"], [])

    def test_request_outside_available_window_does_not_claim_coverage_or_call_api(self):
        now = datetime(2026, 12, 6, tzinfo=timezone.utc)
        calls = []
        result = fetch_github_events(
            "example-user",
            "synthetic-token",
            datetime(2026, 9, 1, tzinfo=timezone.utc),
            datetime(2026, 9, 2, tzinfo=timezone.utc),
            now=now,
            opener=lambda *args, **kwargs: calls.append(args),
        )
        self.assertEqual(result["status"], "not_available")
        self.assertIsNone(result["coverage_start_utc"])
        self.assertIsNone(result["coverage_end_utc"])
        self.assertEqual(calls, [])

    def test_fetch_requires_token_without_making_request(self):
        calls = []
        with self.assertRaises(ValueError):
            fetch_github_events(
                "example-user",
                "",
                datetime(2026, 12, 1, tzinfo=timezone.utc),
                datetime(2026, 12, 6, tzinfo=timezone.utc),
                opener=lambda *args, **kwargs: calls.append(args),
            )
        self.assertEqual(calls, [])

    def test_graphql_contribution_calendar_stores_day_precision_counts_without_repo_secrets(self):
        captured = {}

        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            return FakeResponse(
                {
                    "data": {
                        "user": {
                            "contributionsCollection": {
                                "contributionCalendar": {
                                    "totalContributions": 7,
                                    "weeks": [
                                        {
                                            "contributionDays": [
                                                {"date": "2026-11-28", "contributionCount": 5},
                                                {"date": "2026-11-29", "contributionCount": 2},
                                            ]
                                        }
                                    ],
                                }
                            }
                        }
                    }
                }
            )

        result = fetch_github_contribution_calendar(
            "example-user",
            "ghp_synthetic",
            now=datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc),
            opener=opener,
            sleep=lambda _: None,
        )
        self.assertEqual(captured["url"], "https://api.github.com/graphql")
        self.assertEqual(result["total_contributions"], 7)
        self.assertEqual(len(result["records"]), 2)
        self.assertEqual(result["records"][0]["timestamp_precision"], "day")
        self.assertEqual(result["records"][0]["event_type"], "daily_contribution")
        self.assertEqual(result["records"][0]["quantity"], 5)


if __name__ == "__main__":
    unittest.main()
