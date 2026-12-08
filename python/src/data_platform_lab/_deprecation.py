"""Warn code outside the lab that imports a deprecated lab path.

Each pure-alias module (``docs/architecture/deprecations.md``) binds the package module it names
through ``sys.modules`` and calls :func:`warn_moved` just before. The warning is attributed to the
code that imported the path, not to the alias or the import machinery, and the lab's own modules
never raise it: they import the packages directly.
"""

from __future__ import annotations

import sys
import warnings
from types import FrameType

DEPRECATIONS = "docs/architecture/deprecations.md"


class LabAliasDeprecationWarning(DeprecationWarning):
    """A deprecated ``data_platform_lab`` path was imported; import its package module instead."""


def _in_importlib(frame: FrameType) -> bool:
    """Whether the frame runs importlib code, frozen or not (``importlib.import_module``)."""
    name = frame.f_globals.get("__name__")
    return isinstance(name, str) and (name == "importlib" or name.startswith("importlib."))


def _uncounted(frame: FrameType) -> bool:
    """Whether :func:`warnings.warn` skips the frame when it counts ``stacklevel``.

    The warnings machinery leaves out importlib's frozen bootstrap frames (a filename containing
    both ``importlib`` and ``_bootstrap``), so they must not be counted here either.
    """
    filename = frame.f_code.co_filename
    return "importlib" in filename and "_bootstrap" in filename


def _in_lab(frame: FrameType) -> bool:
    """Whether the frame runs a lab module, also one run as a script (``python -m``)."""
    spec = frame.f_globals.get("__spec__")
    for name in (frame.f_globals.get("__name__"), getattr(spec, "name", None)):
        if isinstance(name, str) and (
            name == "data_platform_lab" or name.startswith("data_platform_lab.")
        ):
            return True
    return False


def warn_moved(old: str, new: str) -> None:
    """Warn that ``old`` was imported and is deprecated in favour of ``new``.

    Call it from the alias module itself, at import. It does nothing when the importing code is a
    lab module, or when the alias runs as a script (``python -m``), which imports nothing.
    """
    if old == "__main__":
        return
    stacklevel = 2  # 1 is this function, 2 the alias module that called it.
    frame = sys._getframe(1).f_back
    while frame is not None and _in_importlib(frame):
        if not _uncounted(frame):
            stacklevel += 1
        frame = frame.f_back
    if frame is None or _in_lab(frame):
        return
    warnings.warn(
        f"{old} is deprecated: import {new} instead. The lab path is removed in a later "
        f"Phase 9 step; see {DEPRECATIONS}.",
        LabAliasDeprecationWarning,
        stacklevel=stacklevel + 1,
    )
