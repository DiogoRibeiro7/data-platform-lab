"""Deprecated alias of :mod:`data_platform_core.tables`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.tables as _core
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import Row as Row
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256
from data_platform_core.tables import canonical_value as canonical_value

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
