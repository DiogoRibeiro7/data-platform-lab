"""Deprecated alias of :mod:`data_platform_connectors.object_storage.roles`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.object_storage.roles as _connectors
from data_platform_connectors.object_storage import r2 as cloudflare  # noqa: F401 - public name
from data_platform_connectors.object_storage.roles import ACCOUNT_ID as ACCOUNT_ID
from data_platform_connectors.object_storage.roles import ARGUMENT as ARGUMENT
from data_platform_connectors.object_storage.roles import CURATED_PREFIX as CURATED_PREFIX
from data_platform_connectors.object_storage.roles import DERIVED as DERIVED
from data_platform_connectors.object_storage.roles import (
    LEGACY_ACCESS_KEY_ID as LEGACY_ACCESS_KEY_ID,
)
from data_platform_connectors.object_storage.roles import (
    LEGACY_SECRET_ACCESS_KEY as LEGACY_SECRET_ACCESS_KEY,
)
from data_platform_connectors.object_storage.roles import (
    LEGACY_SESSION_TOKEN as LEGACY_SESSION_TOKEN,
)
from data_platform_connectors.object_storage.roles import PROVIDER_FILES as PROVIDER_FILES
from data_platform_connectors.object_storage.roles import ROLES as ROLES
from data_platform_connectors.object_storage.roles import CredentialPair as CredentialPair
from data_platform_connectors.object_storage.roles import ObjectStoreSettings as ObjectStoreSettings
from data_platform_connectors.object_storage.roles import RoleSpec as RoleSpec
from data_platform_connectors.object_storage.roles import StorageRole as StorageRole
from data_platform_connectors.object_storage.roles import describe_roles as describe_roles
from data_platform_connectors.object_storage.roles import (
    resolve_object_store as resolve_object_store,
)
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_connectors.object_storage.selection import S3Storage as S3Storage
from data_platform_connectors.object_storage.selection import (
    StorageConfigurationError as StorageConfigurationError,
)
from data_platform_core.config.environment import PROCESS as PROCESS
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.secrets import Secret as Secret

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
