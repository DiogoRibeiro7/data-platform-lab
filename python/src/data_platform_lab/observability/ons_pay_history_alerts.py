"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.history_alerts`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.history_alerts as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.monitoring.alert_policy import AlertPolicy as AlertPolicy
from data_platform_pipelines.ons_pay.monitoring.alert_policy import (
    AlertPolicyError as AlertPolicyError,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import AlertStatus as AlertStatus
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    HistoryAlertCheck as HistoryAlertCheck,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    HistoryAlertError as HistoryAlertError,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    HistoryAlertReport as HistoryAlertReport,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import PolicyState as PolicyState
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    evaluate_ons_pay_history_alerts as evaluate_ons_pay_history_alerts,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    format_history_alerts_prometheus as format_history_alerts_prometheus,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthSample as HealthSample
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    ReleaseHealthArchive as ReleaseHealthArchive,
)
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
