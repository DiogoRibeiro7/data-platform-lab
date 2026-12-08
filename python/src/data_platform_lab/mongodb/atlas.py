"""Deprecated alias of :mod:`data_platform_connectors.document.mongodb.atlas`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.document.mongodb.atlas as _connectors
from data_platform_connectors.document.mongodb.atlas import ACCESS_MEDIA as ACCESS_MEDIA
from data_platform_connectors.document.mongodb.atlas import BASE_URL as BASE_URL
from data_platform_connectors.document.mongodb.atlas import CLUSTER_MEDIA as CLUSTER_MEDIA
from data_platform_connectors.document.mongodb.atlas import COMMENT as COMMENT
from data_platform_connectors.document.mongodb.atlas import FREE_INSTANCE as FREE_INSTANCE
from data_platform_connectors.document.mongodb.atlas import MAX_MINUTES as MAX_MINUTES
from data_platform_connectors.document.mongodb.atlas import TOKEN_PATH as TOKEN_PATH
from data_platform_connectors.document.mongodb.atlas import AtlasApi as AtlasApi
from data_platform_connectors.document.mongodb.atlas import AtlasApiError as AtlasApiError
from data_platform_connectors.document.mongodb.atlas import ClusterTier as ClusterTier
from data_platform_connectors.document.mongodb.atlas import TierRejected as TierRejected
from data_platform_connectors.document.mongodb.atlas import Transport as Transport
from data_platform_connectors.document.mongodb.atlas import parse_cluster as parse_cluster
from data_platform_connectors.document.mongodb.atlas import require_free_tier as require_free_tier
from data_platform_connectors.document.mongodb.atlas import runner_address as runner_address
from data_platform_connectors.document.mongodb.atlas import urllib_transport as urllib_transport
from data_platform_connectors.document.mongodb.settings import AtlasApiSettings as AtlasApiSettings
from data_platform_connectors.document.mongodb.settings import MongoSettings as MongoSettings

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
