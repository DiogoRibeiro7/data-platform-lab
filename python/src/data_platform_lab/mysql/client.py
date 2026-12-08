"""Deprecated alias of :mod:`data_platform_connectors.relational.mysql.client`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.mysql.client as _connectors
from data_platform_connectors.relational.mysql.client import Connection as Connection
from data_platform_connectors.relational.mysql.client import Connector as Connector
from data_platform_connectors.relational.mysql.client import Cursor as Cursor
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import MySQLError as MySQLError
from data_platform_connectors.relational.mysql.client import Params as Params
from data_platform_connectors.relational.mysql.client import ReadOnlyViolation as ReadOnlyViolation
from data_platform_connectors.relational.mysql.client import Row as Row
from data_platform_connectors.relational.mysql.client import Timeouts as Timeouts
from data_platform_connectors.relational.mysql.client import Transaction as Transaction
from data_platform_connectors.relational.mysql.client import as_int as as_int
from data_platform_connectors.relational.mysql.client import (
    is_read_only_statement as is_read_only_statement,
)
from data_platform_connectors.relational.mysql.client import pymysql_connector as pymysql_connector
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.mysql.client import sanitise as sanitise
from data_platform_connectors.relational.tidb.settings import TidbSettings as TidbSettings

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
