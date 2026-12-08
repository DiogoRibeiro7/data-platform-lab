"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.postgres_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.postgres_cli as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.selection import S3Storage as S3Storage
from data_platform_connectors.object_storage.selection import add_s3_arguments as add_s3_arguments
from data_platform_connectors.object_storage.selection import s3_from_arguments as s3_from_arguments
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.postgres_cli import TABLES as TABLES
from data_platform_pipelines.ons_pay.postgres_cli import main as main
from data_platform_pipelines.ons_pay.publish_cli import run_publication as run_publication
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationArchive as PublicationArchive,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_attempt_id as validate_attempt_id,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_target_id as validate_target_id,
)
from data_platform_pipelines.ons_pay.refresh import RefreshInput as RefreshInput
from data_platform_pipelines.ons_pay.refresh import RefreshSource as RefreshSource
from data_platform_pipelines.ons_pay.refresh import RemoteRefreshSource as RemoteRefreshSource
from data_platform_pipelines.ons_pay.refresh import plan_ons_pay_refresh as plan_ons_pay_refresh
from data_platform_pipelines.ons_pay.refresh import refresh_ons_pay as refresh_ons_pay
from data_platform_pipelines.registry.fetch import RegistryFetchOptions as RegistryFetchOptions

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
