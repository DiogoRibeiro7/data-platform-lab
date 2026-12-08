"""Deprecated alias of :mod:`data_platform_core.observability.tracker`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.observability.tracker as _core
from data_platform_core.observability.tracker import RunMetadata as RunMetadata
from data_platform_core.observability.tracker import RunTracker as RunTracker
from data_platform_core.observability.tracker import Timer as Timer
from data_platform_core.observability.tracker import format_run_metadata as format_run_metadata
from data_platform_core.observability.tracker import generate_run_id as generate_run_id
from data_platform_core.observability.tracker import logger as logger
from data_platform_core.observability.tracker import metadata_to_dict as metadata_to_dict

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
