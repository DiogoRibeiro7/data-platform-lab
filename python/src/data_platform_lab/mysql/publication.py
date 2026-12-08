"""Deprecated alias of :mod:`data_platform_connectors.relational.mysql.publication`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.mysql.publication as _connectors
from data_platform_connectors.parquet import read_parquet_rows as read_parquet_rows
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import Row as Row
from data_platform_connectors.relational.mysql.client import as_int as as_int
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.mysql.publication import LEDGER as LEDGER
from data_platform_connectors.relational.mysql.publication import LEDGER_DDL as LEDGER_DDL
from data_platform_connectors.relational.mysql.publication import MAX_ATTEMPTS as MAX_ATTEMPTS
from data_platform_connectors.relational.mysql.publication import LedgerEntry as LedgerEntry
from data_platform_connectors.relational.mysql.publication import MySQLSink as MySQLSink
from data_platform_connectors.relational.mysql.publication import MySQLVerifier as MySQLVerifier
from data_platform_connectors.relational.mysql.publication import PublicationPlan as PublicationPlan
from data_platform_connectors.relational.mysql.publication import Receipt as Receipt
from data_platform_connectors.relational.mysql.publication import Sink as Sink
from data_platform_connectors.relational.mysql.publication import Verifier as Verifier
from data_platform_connectors.relational.mysql.publication import publish as publish
from data_platform_connectors.relational.mysql.publication import verify as verify
from data_platform_connectors.relational.mysql.types import family as family
from data_platform_connectors.relational.mysql.types import mysql_type as mysql_type
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
