"""Deprecated alias of :mod:`data_platform_connectors.analytical.engine`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.analytical.engine as _connectors
from data_platform_connectors.analytical.engine import DEFAULT_POLICY as DEFAULT_POLICY
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import AnalyticalError as AnalyticalError
from data_platform_connectors.analytical.engine import Connector as Connector
from data_platform_connectors.analytical.engine import ExecutionPlan as ExecutionPlan
from data_platform_connectors.analytical.engine import Policy as Policy
from data_platform_connectors.analytical.engine import QueryResult as QueryResult
from data_platform_connectors.analytical.engine import local_connector as local_connector
from data_platform_connectors.analytical.engine import motherduck_connector as motherduck_connector
from data_platform_connectors.analytical.engine import parse_plan as parse_plan
from data_platform_connectors.analytical.engine import quote as quote
from data_platform_connectors.analytical.engine import sanitise as sanitise
from data_platform_connectors.analytical.motherduck.settings import (
    MotherDuckSettings as MotherDuckSettings,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
