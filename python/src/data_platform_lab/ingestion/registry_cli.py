"""Deprecated alias of :mod:`data_platform_pipelines.registry.cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.ingestion.registry_cli``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.registry.cli as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.arguments import ArgumentError as ArgumentError
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.registry.cli import main as main
from data_platform_pipelines.registry.fetch import RegistryFetchOptions as RegistryFetchOptions
from data_platform_pipelines.registry.fetch import ingest_registry_fetch as ingest_registry_fetch
from data_platform_pipelines.registry.fetch import plan_registry_fetch as plan_registry_fetch
from data_platform_pipelines.registry.handoff import HandoffError as HandoffError
from data_platform_pipelines.registry.handoff import ingest_handoff as ingest_handoff

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
