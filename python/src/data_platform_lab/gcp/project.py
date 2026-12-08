"""Deprecated alias of :mod:`data_platform_connectors.google.project`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.project as _connectors
from data_platform_connectors.google.auth import Transport as Transport
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import from_http as from_http
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.project import BILLING_URL as BILLING_URL
from data_platform_connectors.google.project import PROJECT_URL as PROJECT_URL
from data_platform_connectors.google.project import BillingPolicyError as BillingPolicyError
from data_platform_connectors.google.project import BillingState as BillingState
from data_platform_connectors.google.project import TargetMismatchError as TargetMismatchError
from data_platform_connectors.google.project import enforce_billing as enforce_billing
from data_platform_connectors.google.project import get_json as get_json
from data_platform_connectors.google.project import read_billing as read_billing
from data_platform_connectors.google.project import read_project as read_project
from data_platform_connectors.google.settings import GcpProject as GcpProject

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
