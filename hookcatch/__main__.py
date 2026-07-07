"""Command-line entry point: ``python -m hookcatch`` or ``hookcatch``."""
from __future__ import annotations

import argparse
import sys

from .server import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hookcatch",
        description="Local webhook inspector — capture and inspect HTTP requests.",
    )
    parser.add_argument(
        "--host", default="127.0.0.1",
        help="interface to bind (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port", "-p", type=int, default=8099,
        help="port to listen on (default: 8099)",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=100,
        help="maximum number of captured requests to keep in memory (default: 100)",
    )
    args = parser.parse_args(argv)

    httpd = serve(args.host, args.port)
    url = f"http://{args.host}:{args.port}"
    print(f"hookcatch listening on {url}")
    print(f"  dashboard:  {url}/")
    print(f"  requests:   {url}/_/requests")
    print(f"  clear:      POST {url}/_/clear")
    print("(Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping...")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
