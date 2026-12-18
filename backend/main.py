"""
The deployment entry point.

Vercel's Python runtime looks for a recognised file at the project root —
main.py is one — and serves the ASGI application it exports as `app`. Because
this file sits at the root, the `app` package beside it is importable with no
path juggling.

Everything real lives in app/main.py. Locally you can still run
`uvicorn app.main:app`; both reach exactly the same application.
"""

from __future__ import annotations

import logging

from app.db import init_db
from app.main import app

logger = logging.getLogger("defendmyrepo.entry")

# On a long-running server FastAPI's lifespan creates the tables. A serverless
# bridge does not always run lifespan events, so do it here as well:
# create_all only adds what is missing, so running it twice is harmless.
#
# A failure here must not take the whole function down. If it did, even
# /api/health would return an opaque 500, and there would be no way to tell a
# bad DATABASE_URL apart from a broken deployment.
try:
    init_db()
except Exception:  # noqa: BLE001 - deliberately broad: boot must not fail
    logger.exception("could not prepare the database at startup")

__all__ = ["app"]
