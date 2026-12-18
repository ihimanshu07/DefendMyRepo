"""
Vercel's entry point for the API.

Vercel's Python runtime imports this module and serves the ASGI application
it exports as `app`. Everything real lives in `app/main.py`; this file only
makes that package importable and re-exports it, so running locally with
uvicorn and running on Vercel execute exactly the same code.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Vercel puts only this file's own directory on the import path, so without
# this the `app` package next door is invisible and the function dies at boot
# with ModuleNotFoundError before it can report anything useful.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402

logger = logging.getLogger("defendmyrepo.vercel")

# On a long-running server FastAPI's lifespan creates the tables. A serverless
# bridge does not always run lifespan events, so do it here as well: create_all
# only adds what is missing, and running it twice is harmless.
#
# A failure here must not take the whole function down. If it did, even
# /api/health would return an opaque 500 and there would be no way to tell a
# bad DATABASE_URL from a broken deployment.
try:
    init_db()
except Exception:  # noqa: BLE001 - deliberately broad: boot must not fail
    logger.exception("could not prepare the database at startup")

__all__ = ["app"]
