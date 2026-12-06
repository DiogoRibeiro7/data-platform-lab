"""Argument parsing that never echoes what the operator typed.

``argparse`` quotes the offending argument in its error message, and that argument may be a secret
pasted in the wrong place. :class:`SafeParser` raises :class:`ArgumentError` with a fixed message
that names only the program.
"""

from __future__ import annotations

import argparse
from typing import NoReturn


class ArgumentError(ValueError):
    """Invalid CLI syntax, whose raw arguments must not be echoed."""


class SafeParser(argparse.ArgumentParser):
    """Keep argument failures machine-readable without echoing secret input."""

    def error(self, message: str) -> NoReturn:
        raise ArgumentError(f"Invalid or missing arguments; use {self.prog} --help.")
