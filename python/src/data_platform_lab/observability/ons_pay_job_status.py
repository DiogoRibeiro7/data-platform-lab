"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.job_status`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.job_status as _pipelines
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.monitoring.job_status import JobRun as JobRun
from data_platform_pipelines.ons_pay.monitoring.job_status import JobStatusError as JobStatusError
from data_platform_pipelines.ons_pay.monitoring.job_status import JobStatusReport as JobStatusReport
from data_platform_pipelines.ons_pay.monitoring.job_status import (
    inspect_ons_pay_job as inspect_ons_pay_job,
)
from data_platform_pipelines.ons_pay.refresh import RemoteRefreshSource as RemoteRefreshSource
from data_platform_pipelines.ons_pay.refresh_job import RefreshJob as RefreshJob
from data_platform_pipelines.ons_pay.refresh_job import load_refresh_job as load_refresh_job

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
