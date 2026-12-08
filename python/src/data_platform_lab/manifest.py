"""Deprecated alias of :mod:`data_platform_core.manifest`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.manifest as _core
from data_platform_core.manifest import MANIFEST_REQUIRED_KEYS as MANIFEST_REQUIRED_KEYS
from data_platform_core.manifest import generate_run_id as generate_run_id
from data_platform_core.manifest import logger as logger
from data_platform_core.manifest import read_manifest as read_manifest
from data_platform_core.manifest import validate_manifest as validate_manifest
from data_platform_core.manifest import write_manifest as write_manifest

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
