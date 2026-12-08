"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.release_history`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.release_history as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.monitoring.release_health import Advice as Advice
from data_platform_pipelines.ons_pay.monitoring.release_health import (
    ReleaseHealthReport as ReleaseHealthReport,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    GenerationTrend as GenerationTrend,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthSample as HealthSample
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthStatus as HealthStatus
from data_platform_pipelines.ons_pay.monitoring.release_history import HealthTrends as HealthTrends
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    ReleaseHealthArchive as ReleaseHealthArchive,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    ReleaseHistoryError as ReleaseHistoryError,
)
from data_platform_pipelines.ons_pay.monitoring.release_history import TrendSummary as TrendSummary
from data_platform_pipelines.ons_pay.monitoring.release_history import (
    format_trends_csv as format_trends_csv,
)
from data_platform_pipelines.ons_pay.release_store import ReleaseState as ReleaseState
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
