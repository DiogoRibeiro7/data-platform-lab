"""Deprecated alias of :mod:`data_platform_connectors.google.firestore`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.firestore as _connectors
from data_platform_connectors.document.publication import LEDGER as LEDGER
from data_platform_connectors.document.publication import Document as Document
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.auth import Transport as Transport
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.firestore import AGGREGATIONS as AGGREGATIONS
from data_platform_connectors.google.firestore import CONTRACTS as CONTRACTS
from data_platform_connectors.google.firestore import DATABASE_URL as DATABASE_URL
from data_platform_connectors.google.firestore import MAX_BATCH as MAX_BATCH
from data_platform_connectors.google.firestore import MAX_DEPTH as MAX_DEPTH
from data_platform_connectors.google.firestore import MAX_DOCUMENT_BYTES as MAX_DOCUMENT_BYTES
from data_platform_connectors.google.firestore import MAX_READ as MAX_READ
from data_platform_connectors.google.firestore import OPERATORS as OPERATORS
from data_platform_connectors.google.firestore import ClientFactory as ClientFactory
from data_platform_connectors.google.firestore import DocumentRejectedError as DocumentRejectedError
from data_platform_connectors.google.firestore import FirestoreAdapter as FirestoreAdapter
from data_platform_connectors.google.firestore import Page as Page
from data_platform_connectors.google.firestore import PartialWriteError as PartialWriteError
from data_platform_connectors.google.firestore import default_client as default_client
from data_platform_connectors.google.firestore import document_id as document_id
from data_platform_connectors.google.firestore import document_size as document_size
from data_platform_connectors.google.firestore import estimated_storage as estimated_storage
from data_platform_connectors.google.firestore import name_size as name_size
from data_platform_connectors.google.firestore import value_size as value_size
from data_platform_connectors.google.project import get_json as get_json
from data_platform_connectors.google.settings import FirestoreSettings as FirestoreSettings

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
