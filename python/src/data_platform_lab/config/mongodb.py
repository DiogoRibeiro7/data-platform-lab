"""Deprecated alias of :mod:`data_platform_connectors.document.mongodb.settings`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.document.mongodb.settings as _connectors
from data_platform_connectors.document.mongodb.settings import ATLAS_CLIENT_ID as ATLAS_CLIENT_ID
from data_platform_connectors.document.mongodb.settings import (
    ATLAS_CLIENT_SECRET as ATLAS_CLIENT_SECRET,
)
from data_platform_connectors.document.mongodb.settings import ATLAS_NAMES as ATLAS_NAMES
from data_platform_connectors.document.mongodb.settings import ATLAS_PROJECT_ID as ATLAS_PROJECT_ID
from data_platform_connectors.document.mongodb.settings import CLUSTER as CLUSTER
from data_platform_connectors.document.mongodb.settings import CONNECT_TIMEOUT as CONNECT_TIMEOUT
from data_platform_connectors.document.mongodb.settings import DATABASE as DATABASE
from data_platform_connectors.document.mongodb.settings import HOST as HOST
from data_platform_connectors.document.mongodb.settings import LEGACY_DATABASE as LEGACY_DATABASE
from data_platform_connectors.document.mongodb.settings import LEGACY_URI as LEGACY_URI
from data_platform_connectors.document.mongodb.settings import MAX_POOL as MAX_POOL
from data_platform_connectors.document.mongodb.settings import NAMES as NAMES
from data_platform_connectors.document.mongodb.settings import PASSWORD as PASSWORD
from data_platform_connectors.document.mongodb.settings import PROVIDER_FILE as PROVIDER_FILE
from data_platform_connectors.document.mongodb.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.document.mongodb.settings import SOCKET_TIMEOUT as SOCKET_TIMEOUT
from data_platform_connectors.document.mongodb.settings import (
    TEMPLATE_REFERENCES as TEMPLATE_REFERENCES,
)
from data_platform_connectors.document.mongodb.settings import URI as URI
from data_platform_connectors.document.mongodb.settings import USERNAME as USERNAME
from data_platform_connectors.document.mongodb.settings import AtlasApiSettings as AtlasApiSettings
from data_platform_connectors.document.mongodb.settings import Deployment as Deployment
from data_platform_connectors.document.mongodb.settings import MongoSettings as MongoSettings
from data_platform_connectors.document.mongodb.settings import (
    resolve_atlas_api as resolve_atlas_api,
)
from data_platform_connectors.document.mongodb.settings import resolve_mongodb as resolve_mongodb
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.hosts import is_loopback as is_loopback
from data_platform_core.config.secrets import Secret as Secret

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
