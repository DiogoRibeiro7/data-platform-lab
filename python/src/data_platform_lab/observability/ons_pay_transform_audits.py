"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.transform_audits`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.transform_audits as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.curation import (
    parse_ingestion_receipt as parse_ingestion_receipt,
)
from data_platform_pipelines.ons_pay.monitoring.batch_audit import BatchAudit as BatchAudit
from data_platform_pipelines.ons_pay.monitoring.batch_audit import MonitorError as MonitorError
from data_platform_pipelines.ons_pay.monitoring.transform_audits import (
    read_transform_audits as read_transform_audits,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
