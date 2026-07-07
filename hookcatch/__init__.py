"""hookcatch — local webhook inspector (pure Python stdlib).

Capture and inspect HTTP requests locally for debugging webhooks from
Stripe, GitHub, Slack, Shopify and friends — no third-party service required.

    >>> from hookcatch import serve
    >>> serve("127.0.0.1", 8099).serve_forever()
"""
from .server import serve
from .store import BinStore, CapturedRequest

__version__ = "0.1.0"
__all__ = ["BinStore", "CapturedRequest", "serve"]
