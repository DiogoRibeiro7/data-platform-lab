"""Deprecated alias of :mod:`data_platform_pipelines.registry.handoff`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.registry.handoff as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.registry.handoff import CanonicalObject as CanonicalObject
from data_platform_pipelines.registry.handoff import HandoffError as HandoffError
from data_platform_pipelines.registry.handoff import HandoffPlan as HandoffPlan
from data_platform_pipelines.registry.handoff import IngestionResult as IngestionResult
from data_platform_pipelines.registry.handoff import ingest_handoff as ingest_handoff
from data_platform_pipelines.registry.handoff import parse_handoff as parse_handoff

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
