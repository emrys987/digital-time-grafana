import json
import unittest

from collector.ingest_api import allowed_ingest_origins, dispatch_ingest_request, validate_bare_domain


TOKEN = "synthetic-local-ingest-token-123456"
ORIGINS = allowed_ingest_origins(None)


class IngestApiTests(unittest.TestCase):
    def _dispatch(self, method, path, body=None, headers=None):
        stored_events = []
        stored_statuses = []

        def store_events(records, dataset_kind):
            stored_events.extend((dataset_kind, row) for row in records)
            return len(records)

        def store_status(source, status, **kwargs):
            stored_statuses.append((source, status, kwargs))

        raw = json.dumps(body).encode("utf-8") if isinstance(body, (dict, list)) else (body or b"")
        req_headers = {"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN}"}
        if headers is not None:
            req_headers.update(headers)
        status, resp_headers, resp_body = dispatch_ingest_request(
            method,
            path,
            req_headers,
            raw,
            expected_token=TOKEN,
            origins=ORIGINS,
            store_events=store_events,
            store_status=store_status,
        )
        return status, resp_headers, resp_body, stored_events, stored_statuses

    def test_rejects_tokens_passed_in_query_string(self):
        status, _, body, _, _ = self._dispatch("POST", f"/v1/screen-time?token={TOKEN}", {"intervals": []})
        self.assertEqual(status, 400)
        self.assertIn("query", body["error"])

    def test_requires_valid_bearer_token(self):
        status, _, _, events, _ = self._dispatch(
            "POST",
            "/v1/screen-time",
            {"intervals": [{"application": "Terminal", "start": "2026-12-10T10:00:00Z", "end": "2026-12-10T10:05:00Z"}]},
            headers={"Authorization": "Bearer wrong-token"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(events, [])

    def test_ingests_screen_time_intervals_and_updates_partial_coverage(self):
        status, _, body, events, statuses = self._dispatch(
            "POST",
            "/v1/screen-time",
            {
                "intervals": [
                    {
                        "application": "Visual Studio Code",
                        "category": "development",
                        "operating_system": "macOS",
                        "start": "2026-12-10T10:00:00Z",
                        "end": "2026-12-10T10:15:00Z",
                        "window_title": "secret-document.md",
                    }
                ]
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["stored"], 1)
        dataset_kind, row = events[0]
        self.assertEqual(dataset_kind, "personal")
        self.assertEqual(row["source"], "screen_time")
        self.assertEqual(row["duration_seconds"], 900)
        self.assertNotIn("secret-document", repr(row))
        self.assertEqual(statuses[0][0], "screen_time")
        self.assertEqual(statuses[0][1], "partial")

    def test_browser_focus_accepts_bare_domains_from_extension_origin_and_rejects_urls(self):
        self.assertEqual(validate_bare_domain("www.Moodle.Bogazici.Edu.Tr"), "moodle.bogazici.edu.tr")
        with self.assertRaises(ValueError):
            validate_bare_domain("https://moodle.bogazici.edu.tr/course/view.php?id=99")

        bad_status, _, _, _, _ = self._dispatch(
            "POST",
            "/v1/browser-focus",
            {
                "sessions": [
                    {
                        "domain": "youtube.com",
                        "url": "https://youtube.com/watch?v=secret",
                        "start": "2026-12-10T11:00:00Z",
                        "end": "2026-12-10T11:10:00Z",
                    }
                ]
            },
        )
        self.assertEqual(bad_status, 400)

        ok_status, resp_headers, _, events, _ = self._dispatch(
            "POST",
            "/v1/browser-focus",
            {
                "sessions": [
                    {
                        "domain": "moodle.bogazici.edu.tr",
                        "category": "education",
                        "browser": "Chrome",
                        "start": "2026-12-10T11:00:00Z",
                        "end": "2026-12-10T11:10:00Z",
                    }
                ]
            },
            headers={"Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop"},
        )
        self.assertEqual(ok_status, 201)
        self.assertEqual(
            resp_headers.get("Access-Control-Allow-Origin"),
            "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
        )
        self.assertEqual(events[0][1]["application_name"], "moodle.bogazici.edu.tr")

    def test_ai_usage_ingestion_endpoint_is_removed(self):
        status, _, body, events, statuses = self._dispatch(
            "POST",
            "/v1/ai-usage",
            {"records": []},
        )
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "not found")
        self.assertEqual(events, [])
        self.assertEqual(statuses, [])

    def test_git_commits_rejects_sensitive_content(self):
        bad_git_status, _, _, _, _ = self._dispatch(
            "POST",
            "/v1/git-commits",
            {
                "commits": [
                    {
                        "repository": "course-repo",
                        "commit_hash": "abcdef1234567",
                        "authored_at": "2026-12-10T12:30:00Z",
                        "message": "private commit message",
                    }
                ]
            },
        )
        self.assertEqual(bad_git_status, 400)


if __name__ == "__main__":
    unittest.main()
