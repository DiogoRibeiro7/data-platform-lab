"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.curation`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module reads its four SQL models from its own package
(``data_platform_pipelines.ons_pay``, ``sql/ons_pay_*.sql``); their bytes are the lab's.
"""

import sys

import data_platform_pipelines.ons_pay.curation as _pipelines
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.curation import (
    FUTURE_TIMESTAMP_TOLERANCE as FUTURE_TIMESTAMP_TOLERANCE,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.curation import CuratedArtifact as CuratedArtifact
from data_platform_pipelines.ons_pay.curation import CurationError as CurationError
from data_platform_pipelines.ons_pay.curation import CurationResult as CurationResult
from data_platform_pipelines.ons_pay.curation import IngestedPay as IngestedPay
from data_platform_pipelines.ons_pay.curation import curate_ons_pay as curate_ons_pay
from data_platform_pipelines.ons_pay.curation import (
    parse_ingestion_receipt as parse_ingestion_receipt,
)
from dataexcept import DependencyError as DependencyError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
