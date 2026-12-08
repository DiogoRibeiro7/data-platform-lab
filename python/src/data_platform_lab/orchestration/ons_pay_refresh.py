"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.refresh`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.refresh as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.curation import curate_ons_pay as curate_ons_pay
from data_platform_pipelines.ons_pay.refresh import LoadedSource as LoadedSource
from data_platform_pipelines.ons_pay.refresh import LoadResult as LoadResult
from data_platform_pipelines.ons_pay.refresh import PlannedSource as PlannedSource
from data_platform_pipelines.ons_pay.refresh import RefreshBusyError as RefreshBusyError
from data_platform_pipelines.ons_pay.refresh import RefreshedSource as RefreshedSource
from data_platform_pipelines.ons_pay.refresh import RefreshError as RefreshError
from data_platform_pipelines.ons_pay.refresh import RefreshInput as RefreshInput
from data_platform_pipelines.ons_pay.refresh import RefreshResult as RefreshResult
from data_platform_pipelines.ons_pay.refresh import RefreshSource as RefreshSource
from data_platform_pipelines.ons_pay.refresh import RemoteRefreshSource as RemoteRefreshSource
from data_platform_pipelines.ons_pay.refresh import parse_retrieved_date as parse_retrieved_date
from data_platform_pipelines.ons_pay.refresh import plan_ons_pay_refresh as plan_ons_pay_refresh
from data_platform_pipelines.ons_pay.refresh import refresh_ons_pay as refresh_ons_pay
from data_platform_pipelines.orchestration.run_guard import LocalRunBusyError as LocalRunBusyError
from data_platform_pipelines.orchestration.run_guard import LocalRunGuardError as LocalRunGuardError
from data_platform_pipelines.orchestration.run_guard import guard_local_roots as guard_local_roots
from data_platform_pipelines.registry.fetch import RegistryFetchOptions as RegistryFetchOptions
from data_platform_pipelines.registry.fetch import ingest_registry_fetch as ingest_registry_fetch
from data_platform_pipelines.registry.handoff import ingest_handoff as ingest_handoff
from data_platform_pipelines.registry.handoff import parse_handoff as parse_handoff

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
