"""Deprecated alias of :mod:`data_platform_connectors.google.settings`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.settings as _connectors
from data_platform_connectors.google.settings import ALL_NAMES as ALL_NAMES
from data_platform_connectors.google.settings import ALLOW_BILLING as ALLOW_BILLING
from data_platform_connectors.google.settings import AUTH_MODE as AUTH_MODE
from data_platform_connectors.google.settings import AUTH_MODES as AUTH_MODES
from data_platform_connectors.google.settings import BIGLAKE_CATALOG as BIGLAKE_CATALOG
from data_platform_connectors.google.settings import BIGQUERY_DATASET as BIGQUERY_DATASET
from data_platform_connectors.google.settings import BIGQUERY_LOCATION as BIGQUERY_LOCATION
from data_platform_connectors.google.settings import (
    BIGQUERY_MAX_BYTES_BILLED as BIGQUERY_MAX_BYTES_BILLED,
)
from data_platform_connectors.google.settings import BIGQUERY_MODE as BIGQUERY_MODE
from data_platform_connectors.google.settings import BIGQUERY_MODES as BIGQUERY_MODES
from data_platform_connectors.google.settings import BIGQUERY_NAMES as BIGQUERY_NAMES
from data_platform_connectors.google.settings import DEFAULT_DATABASE as DEFAULT_DATABASE
from data_platform_connectors.google.settings import (
    DEFAULT_MAX_BYTES_BILLED as DEFAULT_MAX_BYTES_BILLED,
)
from data_platform_connectors.google.settings import FEDERATION_NAMES as FEDERATION_NAMES
from data_platform_connectors.google.settings import FIRESTORE_DATABASE as FIRESTORE_DATABASE
from data_platform_connectors.google.settings import FIRESTORE_LOCATION as FIRESTORE_LOCATION
from data_platform_connectors.google.settings import FIRESTORE_NAMES as FIRESTORE_NAMES
from data_platform_connectors.google.settings import GCS_BUCKET as GCS_BUCKET
from data_platform_connectors.google.settings import GCS_LOCATION as GCS_LOCATION
from data_platform_connectors.google.settings import INACTIVE_NAMES as INACTIVE_NAMES
from data_platform_connectors.google.settings import MAX_BYTES_CEILING as MAX_BYTES_CEILING
from data_platform_connectors.google.settings import PROJECT as PROJECT
from data_platform_connectors.google.settings import PROJECT_NAMES as PROJECT_NAMES
from data_platform_connectors.google.settings import PROJECT_NUMBER as PROJECT_NUMBER
from data_platform_connectors.google.settings import PROVIDER_FILE as PROVIDER_FILE
from data_platform_connectors.google.settings import PUBSUB_TOPIC as PUBSUB_TOPIC
from data_platform_connectors.google.settings import SERVICE_ACCOUNT as SERVICE_ACCOUNT
from data_platform_connectors.google.settings import (
    WORKLOAD_IDENTITY_PROVIDER as WORKLOAD_IDENTITY_PROVIDER,
)
from data_platform_connectors.google.settings import BigQuerySettings as BigQuerySettings
from data_platform_connectors.google.settings import FederationSettings as FederationSettings
from data_platform_connectors.google.settings import FirestoreSettings as FirestoreSettings
from data_platform_connectors.google.settings import GcpProject as GcpProject
from data_platform_connectors.google.settings import InactiveServices as InactiveServices
from data_platform_connectors.google.settings import credential_like_names as credential_like_names
from data_platform_connectors.google.settings import resolve_bigquery as resolve_bigquery
from data_platform_connectors.google.settings import resolve_federation as resolve_federation
from data_platform_connectors.google.settings import resolve_firestore as resolve_firestore
from data_platform_connectors.google.settings import resolve_inactive as resolve_inactive
from data_platform_connectors.google.settings import resolve_project as resolve_project
from data_platform_core.config.environment import ResolvedSettings as ResolvedSettings
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.environment import present_names as present_names
from data_platform_core.config.errors import ConfigurationError as ConfigurationError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
