"""Deprecated alias of :mod:`data_platform_connectors.document.publication`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.document.publication as _connectors
from data_platform_connectors.document.publication import LEDGER as LEDGER
from data_platform_connectors.document.publication import Document as Document
from data_platform_connectors.document.publication import DocumentPlan as DocumentPlan
from data_platform_connectors.document.publication import DocumentReceipt as DocumentReceipt
from data_platform_connectors.document.publication import DocumentSink as DocumentSink
from data_platform_connectors.document.publication import publish as publish
from data_platform_connectors.document.publication import verify as verify
from data_platform_core.documents.contracts import DocumentContract as DocumentContract
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
