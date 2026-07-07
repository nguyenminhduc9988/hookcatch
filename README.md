# hookcatch

> Local webhook inspector — capture and inspect HTTP requests with **zero dependencies**.

Debug webhooks from Stripe, GitHub, Slack, Shopify, Twilio and friends
without routing traffic through a third-party service. `hookcatch` is a tiny
server that captures every request it receives and shows you the method,
path, query string, headers and body — locally, in your terminal or a live
browser dashboard.

[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![No dependencies](https://img.shields.io/badge/dependencies-0-success.svg)](#)
[![CI](https://github.com/nguyenminhduc9988/hookcatch/actions/workflows/ci.yml/badge.svg)](https://github.com/nguyenminhduc9988/hookcatch/actions/workflows/ci.yml)

## Why

Inspecting webhooks usually means signing up for webhook.site / RequestBin /
Pipedream and pointing your integration at a public URL. That is fine for a
quick check, but it also ships your payloads (and sometimes secrets) through
someone else's server. `hookcatch` runs locally on `127.0.0.1`, keeps the last
100 requests in memory, and never talks to the internet.

## Install

```bash
pip install hookcatch
```

Or run it directly from source — it has no dependencies:

```bash
python -m hookcatch
# listening on http://127.0.0.1:8099
```

## Usage

Start the server:

```bash
hookcatch
# hookcatch listening on http://127.0.0.1:8099
#   dashboard:  http://127.0.0.1:8099/
#   requests:   http://127.0.0.1:8099/_/requests
```

Point your webhook at it and inspect what arrives:

```bash
curl -X POST http://127.0.0.1:8099/webhook \
  -H 'Content-Type: application/json' \
  -H 'X-Signature: t=...&v1=...' \
  -d '{"event": "payment.created", "amount": 4900}'
```

Open the dashboard (<http://127.0.0.1:8099/>) for a live auto-refreshing view,
or pull captures as JSON:

```bash
curl http://127.0.0.1:8099/_/requests | jq
```

### Expose to the internet (optional)

For local development against a remote service that needs a public callback
URL, tunnel the local port with your tool of choice — for example:

```bash
cloudflared tunnel --url http://127.0.0.1:8099
# or: ngrok http 8099
```

### CLI options

```
hookcatch [--host 127.0.0.1] [--port 8099] [--max 100]
  --host   interface to bind (default 127.0.0.1)
  --port   port to listen on (default 8099)
  --max    max captured requests kept in memory (default 100)
```

## API

Every request is captured **except** a small reserved namespace:

| Method | Path             | Behaviour                                  |
|--------|------------------|--------------------------------------------|
| `GET`  | `/`              | Live HTML dashboard (auto-refreshing)      |
| `GET`  | `/_/requests`    | JSON of the most recent captures           |
| `POST` | `/_/clear`       | Drop all captures, returns the count       |
| `HEAD` | *anything*       | `200 OK`, **not** captured                 |
| *any*  | *anything else*  | Captured and stored                        |

### As a library

```python
from hookcatch import serve

httpd = serve("127.0.0.1", 8099)
print("captured so far:", len(httpd.store))
for req in httpd.store.latest(10):
    print(req.method, req.path, req.headers)
httpd.serve_forever()
```

`hookcatch.BinStore` is a thread-safe, capped log of `CapturedRequest`
objects — use it directly if you want to capture requests inside your own app.

## Features

- **Zero dependencies** — pure Python standard library (`http.server`).
- **Thread-safe** — handles concurrent requests without corruption.
- **Bounded memory** — keeps the most recent `--max` requests only.
- **Every method** — `GET`, `POST`, `PUT`, `DELETE`, `PATCH` are all captured
  with full headers and bodies (binary bodies are base64-encoded).
- **Live dashboard** — dark, auto-refreshing HTML view, no build step.
- **JSON export** — pull captures programmatically for tests and CI.

## Testing webhook receivers in CI

`hookcatch` is handy as a test fixture: start it on a free port, point your
code under test at it, then assert on `store.all()` instead of parsing log
lines. See `tests/test_server.py` for the pattern.

## Contributing

Contributions are welcome. The project is intentionally dependency-free —
prefer the standard library over adding a requirement. Run the suite before
opening a PR:

```bash
pip install ruff pytest pytest-cov
ruff check hookcatch tests
pytest --cov=hookcatch
```

## License

MIT — see [LICENSE](LICENSE).

---

Built by [BigWinner.work](https://bigwinner.work) — AI tools & tax consulting.
Open source by [nguyenminhduc9988](https://github.com/nguyenminhduc9988).
