"""Deprecated alias of :mod:`data_platform_connectors.relational.postgresql.neon`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.postgresql.neon as _connectors
from data_platform_connectors.relational.postgresql.neon import (
    NeonEnvironmentError as NeonEnvironmentError,
)
from data_platform_connectors.relational.postgresql.neon import (
    neon_connection_urls as neon_connection_urls,
)
from data_platform_core.config.dotenv import read_dotenv as read_dotenv
from data_platform_core.config.errors import ConfigurationError as ConfigurationError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
