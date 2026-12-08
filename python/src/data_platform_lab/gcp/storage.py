"""Deprecated alias of :mod:`data_platform_connectors.google.storage`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.storage as _connectors
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import sanitise as sanitise
from data_platform_connectors.google.settings import GcpProject as GcpProject
from data_platform_connectors.google.settings import InactiveServices as InactiveServices
from data_platform_connectors.google.storage import CONTENT_TYPE as CONTENT_TYPE
from data_platform_connectors.google.storage import ClientFactory as ClientFactory
from data_platform_connectors.google.storage import GcsBlobStore as GcsBlobStore
from data_platform_connectors.google.storage import default_client as default_client
from data_platform_connectors.google.storage import open_store as open_store
from data_platform_connectors.object_storage.local import StoredObject as StoredObject
from data_platform_connectors.object_storage.local import normalize_key as normalize_key
from dataexcept import StorageError as StorageError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
