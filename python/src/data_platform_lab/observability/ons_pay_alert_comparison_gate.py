"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate as _pipelines
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    AlertComparisonGate as AlertComparisonGate,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    AlertComparisonGateError as AlertComparisonGateError,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import GateCheck as GateCheck
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    GateEvaluation as GateEvaluation,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    GateOperator as GateOperator,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    GateStatus as GateStatus,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    evaluate_alert_comparison_gate as evaluate_alert_comparison_gate,
)
from data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate import (
    load_alert_comparison_gate as load_alert_comparison_gate,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
