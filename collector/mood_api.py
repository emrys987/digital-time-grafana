"""Local mood-logging service behind the panel's 1-5 buttons.

Grafana only has a read-only database role, so the panel cannot write.  This
small stdlib HTTP server accepts one kind of request (a 1-5 mood score) from
the local Grafana origin and inserts it into ``mood_entries``.  It is meant to
listen on 127.0.0.1 only.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import struct
import threading
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit
import uuid


MOOD_LABELS = {5: "Süper", 4: "İyi", 3: "İdare", 2: "Kötü", 1: "Berbat"}
DEFAULT_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
MAX_BODY_BYTES = 1024

Inserter = Callable[[dict[str, Any]], None]
Reader = Callable[[int, str], list[dict[str, Any]]]

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_WS_CLIENTS = 16
MAX_DAYS = 90


def websocket_accept(key: str) -> str:
    """Sec-WebSocket-Accept value for a client key (RFC 6455, section 4.2.2)."""
    return base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")


def websocket_frame(text: str, opcode: int = 0x1) -> bytes:
    """One unmasked, final server frame."""
    payload = text.encode("utf-8")
    size = len(payload)
    if size < 126:
        header = struct.pack("!BB", 0x80 | opcode, size)
    elif size < 1 << 16:
        header = struct.pack("!BBH", 0x80 | opcode, 126, size)
    else:
        header = struct.pack("!BBQ", 0x80 | opcode, 127, size)
    return header + payload


def read_client_frame(stream: Any) -> tuple[int, bytes] | None:
    """Read one masked client frame; None when the peer is gone."""
    head = stream.read(2)
    if len(head) < 2:
        return None
    opcode = head[0] & 0x0F
    masked = head[1] & 0x80
    size = head[1] & 0x7F
    if size == 126:
        size = struct.unpack("!H", stream.read(2))[0]
    elif size == 127:
        size = struct.unpack("!Q", stream.read(8))[0]
    if not masked or size > 4096:
        return None  # clients must mask; the panel never sends large frames
    mask = stream.read(4)
    data = bytearray(stream.read(size))
    for i in range(len(data)):
        data[i] ^= mask[i % 4]
    return opcode, bytes(data)


class Broadcaster:
    """Sends each new mood entry to every open WebSocket."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: list[Any] = []

    def add(self, stream: Any) -> bool:
        with self._lock:
            if len(self._clients) >= MAX_WS_CLIENTS:
                return False
            self._clients.append(stream)
            return True

    def remove(self, stream: Any) -> None:
        with self._lock:
            if stream in self._clients:
                self._clients.remove(stream)

    def count(self) -> int:
        with self._lock:
            return len(self._clients)

    def publish(self, message: dict[str, Any]) -> int:
        frame = websocket_frame(json.dumps(message, ensure_ascii=False))
        with self._lock:
            clients = list(self._clients)
        sent = 0
        for stream in clients:
            try:
                stream.write(frame)
                stream.flush()
                sent += 1
            except OSError:
                self.remove(stream)
        return sent


def allowed_origins(raw: str | None) -> frozenset[str]:
    values = [item.strip().rstrip("/") for item in (raw or "").split(",") if item.strip()]
    return frozenset(values or DEFAULT_ORIGINS)


def mood_entry(payload: Any, now: datetime | None = None) -> dict[str, Any]:
    """Validate a request body and build the row to insert."""
    if not isinstance(payload, dict):
        raise ValueError("Body must be a JSON object")
    score = payload.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or score not in MOOD_LABELS:
        raise ValueError("score must be an integer from 1 to 5")
    dataset_kind = payload.get("dataset_kind", "personal")
    if dataset_kind not in {"personal", "synthetic"}:
        raise ValueError("dataset_kind must be personal or synthetic")
    logged_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return {
        "dataset_kind": dataset_kind,
        "entry_id": str(uuid.uuid4()),
        "logged_at_utc": logged_at.isoformat(),
        "score": score,
    }


def insert_mood_entry(entry: dict[str, Any]) -> None:
    from collector.storage import connect

    with connect() as connection:
        connection.execute(
            "INSERT INTO mood_entries (dataset_kind, entry_id, logged_at_utc, score) VALUES (%s, %s, %s, %s)",
            (entry["dataset_kind"], entry["entry_id"], entry["logged_at_utc"], entry["score"]),
        )


def read_mood_entries(days: int, dataset_kind: str) -> list[dict[str, Any]]:
    from collector.storage import connect

    since = datetime.now(timezone.utc) - timedelta(days=days)
    with connect() as connection:
        rows = connection.execute(
            "SELECT entry_id, logged_at_utc, score FROM mood_entries WHERE dataset_kind = %s AND logged_at_utc >= %s ORDER BY logged_at_utc",
            (dataset_kind, since),
        ).fetchall()
    return [
        {"entry_id": str(entry_id), "logged_at_utc": logged_at.astimezone(timezone.utc).isoformat(), "score": score}
        for entry_id, logged_at, score in rows
    ]


def entries_query(query: str) -> tuple[int, str]:
    """Parse ?days=&dataset_kind= for the data source; raises ValueError on bad input."""
    params = parse_qs(query)
    raw_days = (params.get("days") or ["7"])[0]
    if not raw_days.isdigit() or not 1 <= int(raw_days) <= MAX_DAYS:
        raise ValueError(f"days must be an integer from 1 to {MAX_DAYS}")
    kind = (params.get("dataset_kind") or ["personal"])[0]
    if kind not in {"personal", "synthetic"}:
        raise ValueError("dataset_kind must be personal or synthetic")
    return int(raw_days), kind


def make_handler(
    origins: frozenset[str],
    insert: Inserter,
    read: Reader | None = None,
    broadcaster: Broadcaster | None = None,
) -> type[BaseHTTPRequestHandler]:
    hub = broadcaster or Broadcaster()

    class MoodHandler(BaseHTTPRequestHandler):
        server_version = "digital-time-mood"
        protocol_version = "HTTP/1.1"  # browsers reject a WebSocket upgrade answered as HTTP/1.0

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
            return  # no request logs: they would hold personal timestamps

        def _origin(self) -> str | None:
            origin = (self.headers.get("Origin") or "").rstrip("/")
            return origin if origin in origins else None

        def _send(self, status: int, body: dict[str, Any] | None, origin: str | None) -> None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
            self.send_response(status)
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            if body is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if data:
                self.wfile.write(data)

        def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib naming
            origin = self._origin()
            if urlsplit(self.path).path not in {"/mood", "/mood/entries"} or origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            url = urlsplit(self.path)
            if url.path == "/health":
                self._send(200, {"status": "ok", "live_clients": hub.count()}, self._origin())
            elif url.path == "/mood/stream":
                self._stream()
            elif url.path == "/mood/entries":
                self._entries(url.query)
            else:
                self._send(404, {"error": "not found"}, self._origin())

        def _entries(self, query: str) -> None:
            origin = self._origin()
            if origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            if read is None:
                self._send(404, {"error": "not found"}, origin)
                return
            try:
                days, kind = entries_query(query)
            except ValueError as exc:
                self._send(400, {"error": str(exc)}, origin)
                return
            try:
                rows = read(days, kind)
            except Exception:  # noqa: BLE001 - report without leaking connection details
                self._send(503, {"error": "database unavailable"}, origin)
                return
            self._send(200, {"dataset_kind": kind, "days": days, "entries": rows}, origin)

        def _stream(self) -> None:
            # Browsers do not apply CORS to WebSockets, so the Origin check here is the only gate.
            origin = self._origin()
            key = self.headers.get("Sec-WebSocket-Key")
            if origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            if (self.headers.get("Upgrade") or "").lower() != "websocket" or not key:
                self._send(426, {"error": "websocket upgrade required"}, origin)
                return
            if not hub.add(self.wfile):
                self._send(503, {"error": "too many live clients"}, origin)
                return
            try:
                self.send_response(101)
                self.send_header("Upgrade", "websocket")
                self.send_header("Connection", "Upgrade")
                self.send_header("Sec-WebSocket-Accept", websocket_accept(key))
                self.end_headers()
                self.wfile.flush()
                self.connection.settimeout(None)
                while True:
                    frame = read_client_frame(self.rfile)
                    if frame is None or frame[0] == 0x8:
                        break
                    if frame[0] == 0x9:  # ping -> pong
                        self.wfile.write(websocket_frame(frame[1].decode("utf-8", "replace"), opcode=0xA))
                        self.wfile.flush()
            except (OSError, struct.error):
                pass
            finally:
                hub.remove(self.wfile)
                self.close_connection = True

        def do_POST(self) -> None:  # noqa: N802
            origin = self._origin()
            if origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            if self.path != "/mood":
                self._send(404, {"error": "not found"}, origin)
                return
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                self._send(415, {"error": "use application/json"}, origin)
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(400, {"error": "invalid body size"}, origin)
                return
            try:
                entry = mood_entry(json.loads(self.rfile.read(length)))
            except (ValueError, json.JSONDecodeError) as exc:
                self._send(400, {"error": str(exc)}, origin)
                return
            try:
                insert(entry)
            except Exception:  # noqa: BLE001 - report without leaking connection details
                self._send(503, {"error": "database unavailable"}, origin)
                return
            saved = {**entry, "label": MOOD_LABELS[entry["score"]]}
            self._send(201, saved, origin)
            hub.publish({"type": "mood_entry", **saved})

    return MoodHandler


def serve(host: str, port: int, insert: Inserter = insert_mood_entry, read: Reader = read_mood_entries) -> None:
    origins = allowed_origins(os.environ.get("MOOD_ALLOWED_ORIGINS"))
    server = ThreadingHTTPServer((host, port), make_handler(origins, insert, read))
    server.daemon_threads = True
    print(json.dumps({"service": "mood", "host": host, "port": port, "origins": sorted(origins)}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
