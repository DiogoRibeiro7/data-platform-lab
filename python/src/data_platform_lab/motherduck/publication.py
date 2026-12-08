"""Deprecated alias of :mod:`data_platform_connectors.analytical.motherduck.publication`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.analytical.motherduck.publication as _connectors
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import quote as quote
from data_platform_connectors.analytical.motherduck.publication import LEDGER as LEDGER
from data_platform_connectors.analytical.motherduck.publication import SOURCE_VIEW as SOURCE_VIEW
from data_platform_connectors.analytical.motherduck.publication import LedgerEntry as LedgerEntry
from data_platform_connectors.analytical.motherduck.publication import Receipt as Receipt
from data_platform_connectors.analytical.motherduck.publication import TablePlan as TablePlan
from data_platform_connectors.analytical.motherduck.publication import accepted as accepted
from data_platform_connectors.analytical.motherduck.publication import arrow_table as arrow_table
from data_platform_connectors.analytical.motherduck.publication import (
    latest_accepted as latest_accepted,
)
from data_platform_connectors.analytical.motherduck.publication import ledger_ddl as ledger_ddl
from data_platform_connectors.analytical.motherduck.publication import ledger_rows as ledger_rows
from data_platform_connectors.analytical.motherduck.publication import publish as publish
from data_platform_connectors.analytical.motherduck.publication import reconcile as reconcile
from data_platform_connectors.analytical.motherduck.publication import table_exists as table_exists
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
