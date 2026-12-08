"""Deprecated alias of :mod:`data_platform_connectors.document.mongodb.store`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.document.mongodb.store as _connectors
from data_platform_connectors.document.mongodb.settings import MongoSettings as MongoSettings
from data_platform_connectors.document.mongodb.store import MAX_BATCH as MAX_BATCH
from data_platform_connectors.document.mongodb.store import MongoDocumentStore as MongoDocumentStore
from data_platform_connectors.document.mongodb.store import MongoStoreError as MongoStoreError
from data_platform_connectors.document.mongodb.store import guard as guard
from data_platform_connectors.document.mongodb.store import load_driver as load_driver
from data_platform_connectors.document.mongodb.store import sanitise as sanitise
from data_platform_connectors.document.publication import LEDGER as LEDGER
from data_platform_connectors.document.publication import Document as Document

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
