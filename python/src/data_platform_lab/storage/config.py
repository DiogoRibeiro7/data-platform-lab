"""Deprecated alias of :mod:`data_platform_connectors.object_storage.selection`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.object_storage.selection as _connectors
from data_platform_connectors.object_storage.local import normalize_key as normalize_key
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_connectors.object_storage.selection import S3Storage as S3Storage
from data_platform_connectors.object_storage.selection import (
    StorageConfigurationError as StorageConfigurationError,
)
from data_platform_connectors.object_storage.selection import add_s3_arguments as add_s3_arguments
from data_platform_connectors.object_storage.selection import s3_from_arguments as s3_from_arguments

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
