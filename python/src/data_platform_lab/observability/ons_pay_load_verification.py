"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.load_verification`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.load_verification as _pipelines
from data_platform_connectors.object_storage.local import normalize_key as normalize_key
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_connectors.object_storage.selection import S3Storage as S3Storage
from data_platform_pipelines.ons_pay.monitoring.load_verification import Integrity as Integrity
from data_platform_pipelines.ons_pay.monitoring.load_verification import (
    LoadObjectCheck as LoadObjectCheck,
)
from data_platform_pipelines.ons_pay.monitoring.load_verification import (
    LoadVerificationError as LoadVerificationError,
)
from data_platform_pipelines.ons_pay.monitoring.load_verification import (
    LoadVerificationReport as LoadVerificationReport,
)
from data_platform_pipelines.ons_pay.monitoring.load_verification import (
    LoadVerificationStorageError as LoadVerificationStorageError,
)
from data_platform_pipelines.ons_pay.monitoring.load_verification import (
    verify_ons_pay_load as verify_ons_pay_load,
)
from data_platform_pipelines.ons_pay.refresh import parse_retrieved_date as parse_retrieved_date
from data_platform_pipelines.ons_pay.transform import TransformError as TransformError
from data_platform_pipelines.ons_pay.transform import TransformSource as TransformSource
from data_platform_pipelines.ons_pay.transform import (
    plan_ons_pay_transform as plan_ons_pay_transform,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
