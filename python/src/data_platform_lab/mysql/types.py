"""Deprecated alias of :mod:`data_platform_connectors.relational.mysql.types`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.mysql.types as _connectors
from data_platform_connectors.relational.mysql.types import KEY_VARCHAR as KEY_VARCHAR
from data_platform_connectors.relational.mysql.types import family as family
from data_platform_connectors.relational.mysql.types import mysql_type as mysql_type

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
