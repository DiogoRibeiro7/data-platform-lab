"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.release_health`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.release_health as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.monitoring.monitor import MonitorReport as MonitorReport
from data_platform_pipelines.ons_pay.monitoring.monitor import (
    format_prometheus as format_prometheus,
)
from data_platform_pipelines.ons_pay.monitoring.monitor import monitor_ons_pay as monitor_ons_pay
from data_platform_pipelines.ons_pay.monitoring.release_health import Advice as Advice
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    CandidateStatus as CandidateStatus,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    ReleaseHealthError as ReleaseHealthError,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    ReleaseHealthReport as ReleaseHealthReport,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    ReviewedCandidate as ReviewedCandidate,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    RollbackAdvice as RollbackAdvice,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    assess_ons_pay_release as assess_ons_pay_release,
)
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    format_release_prometheus as format_release_prometheus,
)
from data_platform_pipelines.ons_pay.release_store import ReleaseError as ReleaseError
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
