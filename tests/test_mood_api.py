import http.client
import json
import threading
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from collector.mood_api import allowed_origins, make_handler, mood_entry, read_app_summary, rhythm_slots


ORIGIN = "http://localhost:3000"


class MoodEntryTests(unittest.TestCase):
    def test_valid_score_builds_utc_row(self):
        row = mood_entry({"score": 4}, now=datetime(2026, 12, 13, 9, 30, tzinfo=timezone.utc))
        self.assertEqual(row["score"], 4)
        self.assertEqual(row["dataset_kind"], "personal")
        self.assertEqual(row["logged_at_utc"], "2026-12-13T09:30:00+00:00")
        self.assertEqual(len(row["entry_id"]), 36)

    def test_rejects_out_of_range_and_non_integer_scores(self):
        for bad in ({"score": 0}, {"score": 6}, {"score": 3.5}, {"score": "4"}, {"score": True}, {}, [], None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mood_entry(bad)

    def test_rejects_unknown_dataset(self):
        with self.assertRaises(ValueError):
            mood_entry({"score": 3, "dataset_kind": "other"})

    def test_origin_list_defaults_to_local_grafana(self):
        self.assertIn(ORIGIN, allowed_origins(None))
        self.assertEqual(allowed_origins("http://a:1/, http://b:2"), frozenset({"http://a:1", "http://b:2"}))


class RhythmSlotTests(unittest.TestCase):
    def test_builds_168_istanbul_hour_slots_and_preserves_null_vs_zero(self):
        now = datetime(2026, 12, 17, 9, 30, tzinfo=timezone.utc)
        # Dec 11 at 00:00 Istanbul is Dec 10 at 21:00 UTC.
        rows = [
            (datetime(2026, 12, 10, 21, tzinfo=timezone.utc), 0, 0, 0.0, 0.0, 0.0, 0.0, None, None),
            (datetime(2026, 12, 11, 7, tzinfo=timezone.utc), 2, 3, None, 1200.0, None, None, 16.5, 3),
        ]

        slots = rhythm_slots(rows, now)

        self.assertEqual(len(slots), 168)
        self.assertEqual((slots[0]["local_date"], slots[0]["local_hour"]), ("2026-12-11", 0))
        self.assertEqual(slots[0]["bucket_utc"], "2026-12-10T21:00:00+00:00")
        self.assertEqual(slots[0]["github_events"], 0)
        self.assertEqual(slots[0]["screen_seconds"], 0.0)
        self.assertIsNone(slots[0]["weather_code"])
        self.assertIsNone(slots[1]["github_events"])
        # Dec 11 at 10:00 Istanbul is Dec 11 at 07:00 UTC.
        self.assertEqual(slots[10]["spotify_play_count"], 3)
        self.assertIsNone(slots[10]["spotify_listened_seconds"])
        self.assertEqual(slots[10]["temperature_c"], 16.5)
        self.assertEqual(slots[10]["weather_code"], 3)

    def test_rejects_naive_now(self):
        with self.assertRaises(ValueError):
            rhythm_slots([], datetime(2026, 12, 17, 9, 30))


class AppSummaryRhythmTests(unittest.TestCase):
    def test_summary_queries_hourly_view_and_returns_complete_grid(self):
        class Result:
            def __init__(self, rows=(), one=None):
                self.rows = rows
                self.one = one

            def fetchall(self):
                return self.rows

            def fetchone(self):
                return self.one

        class Connection:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def execute(self, sql, params=()):
                normalized = " ".join(sql.split())
                if "FROM hourly_activity" in normalized and "SELECT bucket_utc" in normalized:
                    return Result(rows=[(params[1], 0, 0, 0.0, 0.0, 0.0, 0.0, None, None)])
                if "SELECT count(*)::integer" in normalized:
                    return Result(one=(0, 0))
                return Result()

        with patch("collector.storage.connect", return_value=Connection()):
            summary = read_app_summary(7, "synthetic")

        slots = summary["rhythm"]["slots"]
        self.assertEqual(summary["rhythm"]["timezone"], "Europe/Istanbul")
        self.assertEqual(len(slots), 168)
        first_day = datetime.fromisoformat(slots[0]["local_date"]).date()
        last_day = datetime.fromisoformat(slots[-1]["local_date"]).date()
        self.assertEqual((slots[0]["local_hour"], slots[-1]["local_hour"]), (0, 23))
        self.assertEqual((last_day - first_day).days, 6)
        self.assertEqual(slots[0]["github_events"], 0)
        self.assertIsNone(slots[1]["github_events"])


class MoodServerTests(unittest.TestCase):
    def setUp(self):
        self.saved = []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(frozenset({ORIGIN}), self.saved.append))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response, data

    def test_post_from_grafana_origin_is_saved(self):
        response, data = self.request(
            "POST", "/mood", json.dumps({"score": 5}), {"Origin": ORIGIN, "Content-Type": "application/json"}
        )
        self.assertEqual(response.status, 201)
        self.assertEqual(response.getheader("Access-Control-Allow-Origin"), ORIGIN)
        self.assertEqual(json.loads(data)["label"], "Süper")
        self.assertEqual([row["score"] for row in self.saved], [5])

    def test_other_origins_cannot_write(self):
        for origin in ("https://evil.example", None):
            headers = {"Content-Type": "application/json"}
            if origin:
                headers["Origin"] = origin
            response, _ = self.request("POST", "/mood", json.dumps({"score": 1}), headers)
            self.assertEqual(response.status, 403)
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
        self.assertEqual(self.saved, [])

    def test_form_posts_and_bad_scores_are_rejected(self):
        response, _ = self.request("POST", "/mood", "score=3", {"Origin": ORIGIN, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(response.status, 415)
        response, _ = self.request("POST", "/mood", json.dumps({"score": 9}), {"Origin": ORIGIN, "Content-Type": "application/json"})
        self.assertEqual(response.status, 400)
        self.assertEqual(self.saved, [])

    def test_preflight_allows_json_post(self):
        response, _ = self.request("OPTIONS", "/mood", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
        self.assertEqual(response.status, 204)
        self.assertEqual(response.getheader("Access-Control-Allow-Methods"), "GET, POST")

    def test_database_failure_is_reported_without_details(self):
        def broken(_row):
            raise RuntimeError("password=secret host=db")

        self.server.RequestHandlerClass = make_handler(frozenset({ORIGIN}), broken)
        response, data = self.request("POST", "/mood", json.dumps({"score": 2}), {"Origin": ORIGIN, "Content-Type": "application/json"})
        self.assertEqual(response.status, 503)
        self.assertNotIn(b"secret", data)


if __name__ == "__main__":
    unittest.main()


class MoodLiveTests(unittest.TestCase):
    """WebSocket broadcast and the read endpoint used by the data source plugin."""

    def setUp(self):
        import base64
        import os
        import socket

        from collector.mood_api import Broadcaster

        self.socket_mod = socket
        self.saved = []
        self.hub = Broadcaster()
        rows = [{"entry_id": "e1", "logged_at_utc": "2026-12-14T18:00:00+00:00", "score": 4}]
        self.reads = []

        def reader(days, kind):
            self.reads.append((days, kind))
            if kind == "synthetic":
                raise RuntimeError("db down")
            return rows

        def summarizer(days, kind):
            return {"dataset_kind": kind, "days": days, "spotify": {"play_count": 5, "top_genres": ["indie rock"]}}

        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(frozenset({ORIGIN}), self.saved.append, reader, self.hub, summarizer)
        )
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.key = base64.b64encode(os.urandom(16)).decode()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def open_ws(self, origin=ORIGIN):
        sock = self.socket_mod.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=5)
        lines = ["GET /mood/stream HTTP/1.1", "Host: 127.0.0.1", "Upgrade: websocket", "Connection: Upgrade", f"Sec-WebSocket-Key: {self.key}", "Sec-WebSocket-Version: 13"]
        if origin:
            lines.append(f"Origin: {origin}")
        sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(1)
            if not chunk:
                break
            head += chunk
        return sock, head.decode()

    def test_accept_key_matches_rfc_example(self):
        from collector.mood_api import websocket_accept

        self.assertEqual(websocket_accept("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_new_entry_is_pushed_to_open_socket(self):
        import time

        from collector.mood_api import websocket_accept

        sock, head = self.open_ws()
        self.assertIn("101", head.splitlines()[0])
        self.assertIn(websocket_accept(self.key), head)
        for _ in range(50):
            if self.hub.count() == 1:
                break
            time.sleep(0.02)
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        conn.request("POST", "/mood", json.dumps({"score": 2}), {"Origin": ORIGIN, "Content-Type": "application/json"})
        self.assertEqual(conn.getresponse().status, 201)
        conn.close()
        stream = sock.makefile("rb")
        first, size = stream.read(2)
        self.assertEqual(first, 0x81)
        if size == 126:
            size = int.from_bytes(stream.read(2), "big")
        message = json.loads(stream.read(size))
        stream.close()
        sock.close()
        self.assertEqual((message["type"], message["score"], message["label"]), ("mood_entry", 2, "Kötü"))

    def test_socket_from_other_origin_is_refused(self):
        for origin in ("https://evil.example", None):
            sock, head = self.open_ws(origin)
            sock.close()
            self.assertIn("403", head.splitlines()[0])
        self.assertEqual(self.hub.count(), 0)

    def test_entries_endpoint_validates_and_reports_db_errors(self):
        def get(path, origin=ORIGIN):
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
            conn.request("GET", path, headers={"Origin": origin} if origin else {})
            response = conn.getresponse()
            body = json.loads(response.read() or b"null")
            conn.close()
            return response.status, body

        status, body = get("/mood/entries?days=14")
        self.assertEqual(status, 200)
        self.assertEqual(body["entries"][0]["score"], 4)
        self.assertEqual(self.reads[-1], (14, "personal"))
        self.assertEqual(get("/mood/entries?days=0")[0], 400)
        self.assertEqual(get("/mood/entries?days=abc")[0], 400)
        self.assertEqual(get("/mood/entries?dataset_kind=synthetic"), (503, {"error": "database unavailable"}))
        self.assertEqual(get("/mood/entries", origin="https://evil.example")[0], 403)
        # Native macOS app calls /app/summary without an Origin header; untrusted browser origins are still blocked.
        sum_status, sum_body = get("/app/summary?days=7", origin=None)
        self.assertEqual(sum_status, 200)
        self.assertEqual(sum_body["spotify"]["top_genres"], ["indie rock"])
        self.assertEqual(get("/app/summary?days=7", origin="https://evil.example")[0], 403)
