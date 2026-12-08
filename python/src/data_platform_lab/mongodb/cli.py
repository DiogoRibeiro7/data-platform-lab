"""Deprecated alias of :mod:`data_platform_connectors.cli.mongodb`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.
"""

import sys

import data_platform_connectors.cli.mongodb as _connectors
from data_platform_connectors.cli.mongodb import main as main
from data_platform_connectors.cli.support import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.support import EXIT_DATABASE as EXIT_DATABASE
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.cli.support import add_pin_arguments as add_pin_arguments
from data_platform_connectors.cli.support import emit as emit
from data_platform_connectors.cli.support import is_large as is_large
from data_platform_connectors.cli.support import pinned_source as pinned_source
from data_platform_connectors.document.mongodb import capabilities as capabilities
from data_platform_connectors.document.mongodb import quota as quota
from data_platform_connectors.document.mongodb.atlas import MAX_MINUTES as MAX_MINUTES
from data_platform_connectors.document.mongodb.atlas import AtlasApi as AtlasApi
from data_platform_connectors.document.mongodb.atlas import AtlasApiError as AtlasApiError
from data_platform_connectors.document.mongodb.atlas import TierRejected as TierRejected
from data_platform_connectors.document.mongodb.atlas import Transport as Transport
from data_platform_connectors.document.mongodb.atlas import require_free_tier as require_free_tier
from data_platform_connectors.document.mongodb.atlas import runner_address as runner_address
from data_platform_connectors.document.mongodb.atlas import urllib_transport as urllib_transport
from data_platform_connectors.document.mongodb.settings import MongoSettings as MongoSettings
from data_platform_connectors.document.mongodb.settings import (
    resolve_atlas_api as resolve_atlas_api,
)
from data_platform_connectors.document.mongodb.settings import resolve_mongodb as resolve_mongodb
from data_platform_connectors.document.mongodb.store import MongoDocumentStore as MongoDocumentStore
from data_platform_connectors.document.mongodb.store import MongoStoreError as MongoStoreError
from data_platform_connectors.document.publication import DocumentPlan as DocumentPlan
from data_platform_connectors.document.publication import publish as publish
from data_platform_connectors.document.publication import verify as verify
from data_platform_connectors.providers.registry import assess as assess
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.providers import Action as Action
from data_platform_core.config.providers import gate as gate
from data_platform_core.tables import PublicationError as PublicationError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
