"""Deprecated alias of :mod:`data_platform_connectors.object_storage.s3`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.object_storage.s3 as _connectors
from data_platform_connectors.object_storage.local import StoredObject as StoredObject
from data_platform_connectors.object_storage.local import normalize_key as normalize_key
from data_platform_connectors.object_storage.s3 import MAX_ATTEMPTS as MAX_ATTEMPTS
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_connectors.object_storage.s3 import S3Client as S3Client
from dataexcept import DependencyError as DependencyError
from dataexcept import StorageError as StorageError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
