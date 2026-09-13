"""Shared rate limiter.

One Limiter instance for the whole app. Previously main.py and auth_routes.py
each built their own; both sets of limits did fire (SlowAPIMiddleware applies
the global default, the decorator applies the per-route limit), but they
counted into two independent in-memory stores and only one of them was
reachable as ``app.state.limiter``. Consolidating keeps the counters, the
storage backend and the 429 handler in a single place, so a future move to a
shared backend (Redis) or a change to the key function applies everywhere.

Per-route limits are declared with ``@limiter.limit("N/minute")`` on the route
function, which must take a ``request: Request`` parameter.
"""
import logging
import os

from slowapi import Limiter
from slowapi.util import get_remote_address

logger = logging.getLogger(__name__)

# In-memory counters are per-process: with N uvicorn workers every limit is
# effectively multiplied by N. Point RATE_LIMIT_STORAGE_URI at Redis
# (e.g. "redis://localhost:6379/0") before scaling past a single worker.
_STORAGE_URI = os.getenv("RATE_LIMIT_STORAGE_URI", "").strip()
if not _STORAGE_URI:
    logger.info(
        "Rate limiting is using per-process in-memory storage. Set "
        "RATE_LIMIT_STORAGE_URI to a shared backend if you run >1 worker."
    )

# get_remote_address reads request.client.host. Behind a reverse proxy that is
# the proxy's address, which would collapse every client into one bucket — if
# this app is ever fronted by nginx/IIS, run uvicorn with --proxy-headers and
# a trusted-hosts list, or swap in a key function that reads the validated
# X-Forwarded-For.
# Global ceiling applied to every route by SlowAPIMiddleware. Per-route limits
# on credential and public endpoints are declared on the routes themselves and
# are deliberately NOT configurable — this knob only moves the outer bound.
_DEFAULT_LIMIT = os.getenv("RATE_LIMIT_DEFAULT", "60/minute").strip() or "60/minute"

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[_DEFAULT_LIMIT],
    storage_uri=_STORAGE_URI or None,
)
