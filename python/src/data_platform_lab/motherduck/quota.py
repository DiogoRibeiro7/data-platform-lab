"""Deprecated alias of :mod:`data_platform_connectors.analytical.motherduck.quota`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.analytical.motherduck.quota as _connectors
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import AnalyticalError as AnalyticalError
from data_platform_connectors.analytical.motherduck.quota import ACTIVITY_SQL as ACTIVITY_SQL
from data_platform_connectors.analytical.motherduck.quota import COMPUTE_SQL as COMPUTE_SQL
from data_platform_connectors.analytical.motherduck.quota import STORAGE_SQL as STORAGE_SQL
from data_platform_connectors.analytical.motherduck.quota import activity as activity
from data_platform_connectors.analytical.motherduck.quota import measure as measure
from data_platform_connectors.analytical.motherduck.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_core.config.providers import Basis as Basis
from data_platform_core.config.providers import Measurement as Measurement

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
