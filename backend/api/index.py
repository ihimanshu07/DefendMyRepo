"""
Vercel's entry point for the API.

Vercel's Python runtime looks for a module under `api/` and serves the ASGI
application it exports as `app`. Everything real lives in `app/main.py`; this
file only re-exports it, so running locally with uvicorn and running on Vercel
execute exactly the same code.
"""

from app.main import app

__all__ = ["app"]
