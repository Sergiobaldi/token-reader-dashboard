"""Token Reader app package.

Keep normal package imports light: the floating widget imports
``app.openbot_db`` and must not load FastAPI or require the web ``static``
folder. ``from app import app`` still works via the lazy attribute below.
"""

from __future__ import annotations

__all__ = ["app"]


def __getattr__(name: str):
    if name == "app":
        from .main import app as fastapi_app

        return fastapi_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
