"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.job_preparation`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.job_preparation as _pipelines
from data_platform_connectors.object_storage.selection import S3Storage as S3Storage
from data_platform_pipelines.ons_pay.job_preparation import PreparedRefreshJob as PreparedRefreshJob
from data_platform_pipelines.ons_pay.job_preparation import (
    RefreshJobWriteError as RefreshJobWriteError,
)
from data_platform_pipelines.ons_pay.job_preparation import (
    prepare_refresh_job as prepare_refresh_job,
)
from data_platform_pipelines.ons_pay.job_preparation import save_refresh_job as save_refresh_job
from data_platform_pipelines.ons_pay.refresh import RefreshInput as RefreshInput
from data_platform_pipelines.ons_pay.refresh import RefreshSource as RefreshSource
from data_platform_pipelines.ons_pay.refresh import RemoteRefreshSource as RemoteRefreshSource
from data_platform_pipelines.ons_pay.refresh import plan_ons_pay_refresh as plan_ons_pay_refresh
from data_platform_pipelines.ons_pay.refresh_job import RefreshJob as RefreshJob
from data_platform_pipelines.ons_pay.refresh_job import RefreshJobError as RefreshJobError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
