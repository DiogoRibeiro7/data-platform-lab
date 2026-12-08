"""Deprecated alias of :mod:`data_platform_connectors.parquet`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.parquet as _connectors
from data_platform_connectors.parquet import read_parquet_rows as read_parquet_rows
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import Row as Row

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
