"""Time helpers for Book Pipeline."""

from __future__ import annotations

import time


def current_timestamp() -> str:
    """Return the legacy local timestamp string."""
    return time.strftime("%Y-%m-%d %H:%M:%S")
