"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.bronze`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.ingestion.gdp_resilience_batch``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.gdp_resilience.bronze as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.gdp_resilience.bronze import MAX_OBJECT_BYTES as MAX_OBJECT_BYTES
from data_platform_pipelines.gdp_resilience.bronze import MAX_PLAN_BYTES as MAX_PLAN_BYTES
from data_platform_pipelines.gdp_resilience.bronze import MAX_TOTAL_BYTES as MAX_TOTAL_BYTES
from data_platform_pipelines.gdp_resilience.bronze import REPOSITORY as REPOSITORY
from data_platform_pipelines.gdp_resilience.bronze import ObjectPin as ObjectPin
from data_platform_pipelines.gdp_resilience.bronze import PreparedSource as PreparedSource
from data_platform_pipelines.gdp_resilience.bronze import SourcePin as SourcePin
from data_platform_pipelines.gdp_resilience.bronze import execute_batch as execute_batch
from data_platform_pipelines.gdp_resilience.bronze import main as main
from data_platform_pipelines.gdp_resilience.bronze import prepare_batch as prepare_batch
from data_platform_pipelines.gdp_resilience.bronze import read_sources as read_sources
from data_platform_pipelines.registry.fetch import RegistryFetchOptions as RegistryFetchOptions
from data_platform_pipelines.registry.fetch import ingest_registry_fetch as ingest_registry_fetch
from data_platform_pipelines.registry.fetch import plan_registry_fetch as plan_registry_fetch
from data_platform_pipelines.registry.handoff import HandoffError as HandoffError

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
