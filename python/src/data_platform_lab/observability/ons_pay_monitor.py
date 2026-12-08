"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.monitor`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.monitor as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.catalog import VintageNotFound as VintageNotFound
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.monitoring.batch_audit import BatchAudit as BatchAudit
from data_platform_pipelines.ons_pay.monitoring.batch_audit import BatchStatus as BatchStatus
from data_platform_pipelines.ons_pay.monitoring.batch_audit import MonitorError as MonitorError
from data_platform_pipelines.ons_pay.monitoring.monitor import _METRIC_HELP as _METRIC_HELP
from data_platform_pipelines.ons_pay.monitoring.monitor import CheckState as CheckState
from data_platform_pipelines.ons_pay.monitoring.monitor import MonitorCheck as MonitorCheck
from data_platform_pipelines.ons_pay.monitoring.monitor import MonitorReport as MonitorReport
from data_platform_pipelines.ons_pay.monitoring.monitor import RefreshAudit as RefreshAudit
from data_platform_pipelines.ons_pay.monitoring.monitor import (
    TransformMonitorReport as TransformMonitorReport,
)
from data_platform_pipelines.ons_pay.monitoring.monitor import (
    format_prometheus as format_prometheus,
)
from data_platform_pipelines.ons_pay.monitoring.monitor import monitor_ons_pay as monitor_ons_pay
from data_platform_pipelines.ons_pay.refresh import RefreshError as RefreshError
from data_platform_pipelines.ons_pay.refresh import parse_retrieved_date as parse_retrieved_date

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
