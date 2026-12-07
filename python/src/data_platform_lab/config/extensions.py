"""Extension points: lower layers look up implementations that higher layers register.

A lower layer owns an :class:`ExtensionPoint` and calls :meth:`ExtensionPoint.load` before
each lookup in the registry it guards. A composition root, which may import every layer,
adds loaders that import a higher layer's module and register what that module provides.
A lookup therefore never depends on which module happened to be imported first, and the
lower layer never imports the higher one.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

Loader = Callable[[], None]


class RegistryError(RuntimeError):
    """A registration conflicts with an earlier one, or a required one is missing."""


class ExtensionPoint:
    """Loaders that run before lookups, each until it first completes."""

    def __init__(self, name: str) -> None:
        """Create an extension point without loaders; ``name`` only describes it."""
        self.name = name
        self._lock = threading.Lock()
        self._pending: list[Loader] = []
        self._running = threading.local()

    def __repr__(self) -> str:
        """Name the extension point, not its loaders."""
        return f"ExtensionPoint({self.name!r})"

    def add_loader(self, loader: Loader) -> None:
        """Run ``loader`` before the next lookup, until it first succeeds.

        Loaders must be idempotent. No lock is held while one runs, so it may import modules
        freely; two threads may run it concurrently on first use, and one that raised runs
        again before the next lookup.
        """
        with self._lock:
            self._pending.append(loader)

    def load(self) -> None:
        """Run the loaders that have not yet completed."""
        with self._lock:
            loaders = tuple(self._pending)
        active: set[Loader] = self._running.__dict__.setdefault("loaders", set())
        for loader in loaders:
            if loader in active:
                # A lookup made while this thread runs the loader sees the registrations so far.
                continue
            active.add(loader)
            try:
                loader()
            finally:
                active.discard(loader)
            with self._lock:
                if loader in self._pending:
                    self._pending.remove(loader)
