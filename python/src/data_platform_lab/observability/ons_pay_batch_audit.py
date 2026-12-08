"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.batch_audit`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.batch_audit as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.monitoring.batch_audit import BatchAudit as BatchAudit
from data_platform_pipelines.ons_pay.monitoring.batch_audit import BatchStatus as BatchStatus
from data_platform_pipelines.ons_pay.monitoring.batch_audit import MonitorError as MonitorError
from data_platform_pipelines.ons_pay.monitoring.batch_audit import aware_utc as aware_utc

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
