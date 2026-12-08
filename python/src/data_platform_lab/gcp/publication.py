"""Deprecated alias of :mod:`data_platform_connectors.google.publication`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.publication as _connectors
from data_platform_connectors.google.bigquery import BigQueryAdapter as BigQueryAdapter
from data_platform_connectors.google.bigquery import JobInfo as JobInfo
from data_platform_connectors.google.firestore import FirestoreAdapter as FirestoreAdapter
from data_platform_connectors.google.publication import LEDGER_COLLECTION as LEDGER_COLLECTION
from data_platform_connectors.google.publication import SANDBOX_EXPIRY_DAYS as SANDBOX_EXPIRY_DAYS
from data_platform_connectors.google.publication import (
    ExpiredPublicationError as ExpiredPublicationError,
)
from data_platform_connectors.google.publication import Receipt as Receipt
from data_platform_connectors.google.publication import TablePlan as TablePlan
from data_platform_connectors.google.publication import accepted as accepted
from data_platform_connectors.google.publication import ledger_entries as ledger_entries
from data_platform_connectors.google.publication import publish as publish
from data_platform_connectors.google.publication import reverify as reverify
from data_platform_connectors.google.publication import verify as verify
from data_platform_connectors.google.settings import BigQuerySettings as BigQuerySettings
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
