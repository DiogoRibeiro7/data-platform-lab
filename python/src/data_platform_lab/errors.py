"""Errors shared across packages that carry no configuration values."""

from __future__ import annotations


class Rejected(RuntimeError):
    """The request is refused for safety or failed an acceptance gate."""
