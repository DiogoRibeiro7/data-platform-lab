"""Deprecated alias of :mod:`data_platform_connectors.relational.postgresql.run_metadata`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.postgresql.run_metadata as _connectors
from data_platform_connectors.relational.postgresql.run_metadata import Connection as Connection
from data_platform_connectors.relational.postgresql.run_metadata import Cursor as Cursor
from data_platform_connectors.relational.postgresql.run_metadata import (
    PostgresRunStore as PostgresRunStore,
)
from data_platform_core.observability import RunMetadata as RunMetadata
from dataexcept import DatabaseConnectionError as DatabaseConnectionError
from dataexcept import DependencyError as DependencyError
from dataexcept import QueryExecutionError as QueryExecutionError
from dataexcept import TransactionError as TransactionError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
