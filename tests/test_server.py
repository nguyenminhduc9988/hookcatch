"""Integration tests: spin up a real server on a free port and hit it."""
import http.client
import json
import socket
import threading
from typing import Tuple

import pytest

from hookcatch.server import serve
from hookcatch.store import BinStore


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


@pytest.fixture
def server() -> Tuple[int, BinStore]:
    port = _free_port()
    httpd = serve("127.0.0.1", port)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield port, httpd.store
    httpd.shutdown()
    httpd.server_close()


def _request(
    port: int, method: str, path: str,
    body: str = "", headers: dict | None = None,
) -> http.client.HTTPResponse:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request(method, path, body=body or None, headers=headers or {})
    resp = conn.getresponse()
    resp.read()  # drain
    conn.close()
    return resp


def test_capture_post_with_body_and_headers(server) -> None:
    port, store = server
    resp = _request(
        port,
        "POST",
        "/webhook",
        body='{"event":"ping"}',
        headers={"Content-Type": "application/json", "X-Signature": "abc123"},
    )
    assert resp.status == 200
    assert len(store) == 1
    captured = store.all()[0]
    assert captured.method == "POST"
    assert captured.path == "/webhook"
    assert captured.body == '{"event":"ping"}'
    assert captured.headers.get("X-Signature") == "abc123"


def test_get_requests_json(server) -> None:
    port, store = server
    _request(port, "POST", "/h", body="x")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", "/_/requests")
    resp = conn.getresponse()
    payload = json.loads(resp.read().decode())
    conn.close()
    assert resp.status == 200
    assert payload["count"] == 1
    assert payload["requests"][-1]["path"] == "/h"


def test_dashboard_served_at_root(server) -> None:
    port, store = server
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", "/")
    resp = conn.getresponse()
    body = resp.read().decode()
    conn.close()
    assert resp.status == 200
    assert "hookcatch" in body.lower()
    assert len(store) == 0  # dashboard GET is not captured


def test_clear_endpoint(server) -> None:
    port, store = server
    _request(port, "POST", "/x")
    assert len(store) == 1
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("POST", "/_/clear")
    resp = conn.getresponse()
    payload = json.loads(resp.read().decode())
    conn.close()
    assert resp.status == 200
    assert payload["cleared"] == 1
    assert len(store) == 0


def test_put_delete_patch_captured(server) -> None:
    port, store = server
    _request(port, "PUT", "/u", body="put-body")
    _request(port, "DELETE", "/d")
    _request(port, "PATCH", "/p")
    assert len(store) == 3
    assert [req.method for req in store.all()] == ["PUT", "DELETE", "PATCH"]


def test_query_string_parsed(server) -> None:
    port, store = server
    _request(port, "POST", "/hook?event=push&ref=main&empty=")
    captured = store.all()[0]
    assert captured.query == {"event": "push", "ref": "main", "empty": ""}


def test_head_is_not_captured(server) -> None:
    port, store = server
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("HEAD", "/anything")
    resp = conn.getresponse()
    resp.read()
    conn.close()
    assert resp.status == 200
    assert len(store) == 0
