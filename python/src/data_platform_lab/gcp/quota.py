"""Deprecated alias of :mod:`data_platform_connectors.google.quota`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.quota as _connectors
from data_platform_connectors.document.publication import LEDGER as LEDGER
from data_platform_connectors.google.auth import Transport as Transport
from data_platform_connectors.google.bigquery import BigQueryAdapter as BigQueryAdapter
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import from_http as from_http
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.firestore import CONTRACTS as CONTRACTS
from data_platform_connectors.google.firestore import MAX_READ as MAX_READ
from data_platform_connectors.google.firestore import FirestoreAdapter as FirestoreAdapter
from data_platform_connectors.google.firestore import document_id as document_id
from data_platform_connectors.google.firestore import estimated_storage as estimated_storage
from data_platform_connectors.google.quota import MAX_PAGES as MAX_PAGES
from data_platform_connectors.google.quota import METRICS as METRICS
from data_platform_connectors.google.quota import MONITORING_URL as MONITORING_URL
from data_platform_connectors.google.quota import STORAGE_METRIC as STORAGE_METRIC
from data_platform_connectors.google.quota import bigquery_measurements as bigquery_measurements
from data_platform_connectors.google.quota import (
    estimated_platform_storage as estimated_platform_storage,
)
from data_platform_connectors.google.quota import firestore_measurements as firestore_measurements
from data_platform_connectors.google.quota import month_start as month_start
from data_platform_connectors.google.quota import pacific_midnight as pacific_midnight
from data_platform_connectors.google.quota import projected as projected
from data_platform_connectors.google.settings import FirestoreSettings as FirestoreSettings
from data_platform_core.config.providers import Basis as Basis
from data_platform_core.config.providers import Measurement as Measurement

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
