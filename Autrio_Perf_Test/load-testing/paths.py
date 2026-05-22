"""Path helpers for the load-testing project root and runtime data files."""

from __future__ import annotations

import os
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


def ensure_root_on_path() -> None:
    """Allow script execution when the load-testing directory is not on sys.path."""
    if ROOT_DIR not in sys.path:
        sys.path.insert(0, ROOT_DIR)


def resolve_data_path(filename: str) -> str:
    """Return an absolute path for a file relative to the load-testing root."""
    return os.path.join(ROOT_DIR, filename)
