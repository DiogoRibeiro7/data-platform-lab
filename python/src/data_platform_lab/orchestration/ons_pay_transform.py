"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.transform`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.transform as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.curation import CurationResult as CurationResult
from data_platform_pipelines.ons_pay.curation import IngestedPay as IngestedPay
from data_platform_pipelines.ons_pay.curation import curate_ons_pay as curate_ons_pay
from data_platform_pipelines.ons_pay.curation import (
    parse_ingestion_receipt as parse_ingestion_receipt,
)
from data_platform_pipelines.ons_pay.refresh import parse_retrieved_date as parse_retrieved_date
from data_platform_pipelines.ons_pay.transform import TransformBusyError as TransformBusyError
from data_platform_pipelines.ons_pay.transform import TransformedSource as TransformedSource
from data_platform_pipelines.ons_pay.transform import TransformError as TransformError
from data_platform_pipelines.ons_pay.transform import TransformPlan as TransformPlan
from data_platform_pipelines.ons_pay.transform import TransformResult as TransformResult
from data_platform_pipelines.ons_pay.transform import TransformSource as TransformSource
from data_platform_pipelines.ons_pay.transform import (
    plan_ons_pay_transform as plan_ons_pay_transform,
)
from data_platform_pipelines.ons_pay.transform import transform_ons_pay as transform_ons_pay
from data_platform_pipelines.orchestration.run_guard import LocalRunBusyError as LocalRunBusyError
from data_platform_pipelines.orchestration.run_guard import LocalRunGuardError as LocalRunGuardError
from data_platform_pipelines.orchestration.run_guard import guard_local_roots as guard_local_roots

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
