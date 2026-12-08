"""Deprecated alias of :mod:`data_platform_connectors.analytical.motherduck.account`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.analytical.motherduck.account as _connectors
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import Policy as Policy
from data_platform_connectors.analytical.motherduck.account import LITE_PLANS as LITE_PLANS
from data_platform_connectors.analytical.motherduck.account import Account as Account
from data_platform_connectors.analytical.motherduck.account import read_account as read_account
from data_platform_connectors.analytical.motherduck.account import (
    require_account as require_account,
)
from data_platform_core.errors import Rejected as Rejected

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
