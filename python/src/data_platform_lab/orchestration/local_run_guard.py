"""Deprecated alias of :mod:`data_platform_pipelines.orchestration.run_guard`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.orchestration.run_guard as _pipelines
from data_platform_pipelines.orchestration.run_guard import LocalRunBusyError as LocalRunBusyError
from data_platform_pipelines.orchestration.run_guard import LocalRunGuardError as LocalRunGuardError
from data_platform_pipelines.orchestration.run_guard import guard_local_roots as guard_local_roots

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
