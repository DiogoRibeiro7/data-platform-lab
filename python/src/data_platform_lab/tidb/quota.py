"""Deprecated alias of :mod:`data_platform_connectors.relational.tidb.quota`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.tidb.quota as _connectors
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import MySQLError as MySQLError
from data_platform_connectors.relational.mysql.client import as_int as as_int
from data_platform_connectors.relational.tidb.quota import measure as measure
from data_platform_connectors.relational.tidb.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_core.config.providers import Basis as Basis
from data_platform_core.config.providers import Measurement as Measurement

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
