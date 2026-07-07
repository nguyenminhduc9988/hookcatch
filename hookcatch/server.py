"""HTTP server that captures every request it receives.

Built entirely on the Python standard library (``http.server``). Useful for
locally debugging webhooks from Stripe, GitHub, Slack, Shopify, etc. without
routing traffic through a third-party service like webhook.site or RequestBin.

Reserved paths (the ``/_/`` namespace):
  GET  /               -> live HTML dashboard
  GET  /_/requests     -> JSON of the most recent captures
  POST /_/clear        -> drop all captures, returns the count removed
Every other path/method is captured and stored verbatim.
"""
from __future__ import annotations

import base64
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from .store import BinStore, CapturedRequest

JSON_CONTENT = "application/json"
HTML_CONTENT = "text/html; charset=utf-8"

_DASHBOARD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>hookcatch — local webhook inspector</title>
<meta http-equiv="refresh" content="8">
<style>
  :root { color-scheme: light dark; }
  body { font: 14px/1.5 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
         margin: 0; padding: 24px; background: #0b0e14; color: #e6e6e6; }
  h1 { font-size: 18px; margin: 0 0 4px; }
  p.sub { color: #8a93a6; margin: 0 0 20px; }
  code, a { color: #6cb6ff; }
  .req { background: #121723; border: 1px solid #1f2735; border-radius: 6px;
         padding: 12px 14px; margin-bottom: 12px; }
  .m { display: inline-block; min-width: 56px; font-weight: 700; color: #7ee787; }
  .path { color: #d2a8ff; word-break: break-all; }
  .meta { color: #8a93a6; font-size: 12px; margin-top: 6px; }
  pre { white-space: pre-wrap; word-break: break-all; margin: 8px 0 0; }
  .empty { color: #8a93a6; }
</style>
</head>
<body>
  <h1>hookcatch</h1>
  <p class="sub">Local webhook inspector. Send any HTTP request to this origin
  and it will appear below. JSON: <a href="/_/requests">/_/requests</a>
  &middot; Clear: <code>POST /_/clear</code></p>
  <div id="list"><p class="empty">No requests captured yet.</p></div>
<script>
(async function () {
  try {
    const r = await fetch('/_/requests');
    const d = await r.json();
    const list = document.getElementById('list');
    if (!d.requests || !d.requests.length) {
      list.innerHTML = '<p class="empty">No requests captured yet.</p>';
      return;
    }
    list.innerHTML = d.requests.reverse().map(function (q) {
      const when = new Date(q.timestamp * 1000).toLocaleTimeString();
      const body = q.body ? '<pre>' + q.body + '</pre>' : '';
      const hdrs = Object.keys(q.headers || {}).map(function (k) {
        return k + ': ' + q.headers[k];
      }).join('\\n');
      return '<div class="req"><span class="m">' + q.method + '</span> '
        + '<span class="path">' + q.path + '</span>'
        + '<div class="meta">' + when + ' &middot; ' + (q.client || '')
        + (q.query && Object.keys(q.query).length
          ? ' &middot; query=' + JSON.stringify(q.query) : '')
        + '</div><pre>' + hdrs + '</pre>' + body + '</div>';
    }).join('');
  } catch (e) { /* server may have restarted; the meta refresh will retry */ }
})();
</script>
</body>
</html>
"""


class HookCatchHandler(BaseHTTPRequestHandler):
    """Captures inbound requests into a shared :class:`BinStore`.

    The ``store`` class attribute is bound per-server by :func:`make_handler`,
    so a single process can host multiple isolated stores on different ports.
    """

    store: BinStore  # type: ignore[assignment]

    server_version = "hookcatch/0.1"

    # -- helpers ---------------------------------------------------------
    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return ""
        raw = self.rfile.read(length)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            # Preserve non-text payloads (e.g. binary/protobuf) base64-encoded.
            return "data:application/octet-stream;base64," + base64.b64encode(raw).decode("ascii")

    def _headers_dict(self) -> dict[str, str]:
        return {key: value for key, value in self.headers.items()}

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, obj: Any) -> None:
        self._send(status, JSON_CONTENT, json.dumps(obj).encode("utf-8"))

    def _send_html(self, status: int, text: str) -> None:
        self._send(status, HTML_CONTENT, text.encode("utf-8"))

    def _capture(self) -> None:
        parsed = urlparse(self.path)
        query = {
            key: (values[-1] if values else "")
            for key, values in parse_qs(parsed.query, keep_blank_values=True).items()
        }
        self.store.add(
            CapturedRequest(
                method=self.command,
                path=parsed.path,
                query=query,
                headers=self._headers_dict(),
                body=self._read_body(),
                client=self.client_address[0],
                timestamp=time.time(),
            )
        )
        self._send_json(200, {"ok": True, "captured": 1, "total": len(self.store)})

    def _route(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        if self.command == "GET" and path == "/":
            self._send_html(200, _DASHBOARD)
            return
        if self.command == "GET" and path == "/_/requests":
            recent = [req.to_dict() for req in self.store.latest(50)]
            self._send_json(200, {"count": len(self.store), "requests": recent})
            return
        if self.command == "POST" and path == "/_/clear":
            self._send_json(200, {"ok": True, "cleared": self.store.clear()})
            return
        self._capture()

    # -- HTTP verbs ------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - http.server API
        self._route()

    def do_POST(self) -> None:  # noqa: N802
        self._route()

    def do_PUT(self) -> None:  # noqa: N802
        self._capture()

    def do_DELETE(self) -> None:  # noqa: N802
        self._capture()

    def do_PATCH(self) -> None:  # noqa: N802
        self._capture()

    def do_HEAD(self) -> None:  # noqa: N802
        # HEAD is side-effect-free; acknowledge without capturing.
        self._send_json(200, {"ok": True})

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep stdout quiet; captures are visible via the dashboard.
        return


def make_handler(store: BinStore) -> type[HookCatchHandler]:
    """Return a handler subclass with ``store`` bound as a class attribute."""

    class _Bound(HookCatchHandler):
        pass

    _Bound.store = store
    return _Bound


def serve(
    host: str = "127.0.0.1",
    port: int = 8099,
    store: BinStore | None = None,
) -> ThreadingHTTPServer:
    """Create (but do not start) a threaded HTTP server bound to ``host:port``.

    The returned server is ready for ``serve_forever()`` / ``shutdown()``.
    """
    resolved_store = store if store is not None else BinStore()
    handler = make_handler(resolved_store)
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.store = resolved_store  # convenient access from the caller
    return httpd


__all__ = ["HookCatchHandler", "make_handler", "serve"]
