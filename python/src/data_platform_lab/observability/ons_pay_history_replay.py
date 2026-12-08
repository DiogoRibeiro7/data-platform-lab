"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.history_replay`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.history_replay as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.monitoring.alert_policy import AlertPolicy as AlertPolicy
from data_platform_pipelines.ons_pay.monitoring.history_alerts import AlertStatus as AlertStatus
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    HistoryAlertCheck as HistoryAlertCheck,
)
from data_platform_pipelines.ons_pay.monitoring.history_alerts import (
    HistoryAlertError as HistoryAlertError,
)
from data_platform_pipelines.ons_pay.monitoring.history_replay import HistoryReplay as HistoryReplay
from data_platform_pipelines.ons_pay.monitoring.history_replay import ReplayPoint as ReplayPoint
from data_platform_pipelines.ons_pay.monitoring.history_replay import ReplaySummary as ReplaySummary
from data_platform_pipelines.ons_pay.monitoring.history_replay import (
    format_history_replay_csv as format_history_replay_csv,
)
from data_platform_pipelines.ons_pay.monitoring.history_replay import (
    replay_ons_pay_history_alerts as replay_ons_pay_history_alerts,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthSample as HealthSample
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthStatus as HealthStatus
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    ReleaseHealthArchive as ReleaseHealthArchive,
)
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
