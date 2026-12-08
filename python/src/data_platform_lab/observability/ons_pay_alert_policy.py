"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.alert_policy`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.alert_policy as _pipelines
from data_platform_pipelines.ons_pay.monitoring.alert_policy import AlertPolicy as AlertPolicy
from data_platform_pipelines.ons_pay.monitoring.alert_policy import (
    AlertPolicyError as AlertPolicyError,
)
from data_platform_pipelines.ons_pay.monitoring.alert_policy import (
    load_alert_policy as load_alert_policy,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
