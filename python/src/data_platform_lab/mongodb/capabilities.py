"""Deprecated alias of :mod:`data_platform_connectors.document.mongodb.capabilities`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.

The connectors module's probe-vector seed, ``VECTOR_SEED``, is neutral. The lab's own,
``dpl-mongodb``, is set on it by the lab's package root (``data_platform_lab/__init__.py``), so
the lab's probe vectors hold on either path.
"""

import sys

import data_platform_connectors.document.mongodb.capabilities as _connectors
from data_platform_connectors import vector as vector
from data_platform_connectors.document.mongodb.capabilities import DIMENSIONS as DIMENSIONS
from data_platform_connectors.document.mongodb.capabilities import DOCUMENTS as DOCUMENTS
from data_platform_connectors.document.mongodb.capabilities import EVENTS as EVENTS
from data_platform_connectors.document.mongodb.capabilities import (
    PROBE_COLLECTIONS as PROBE_COLLECTIONS,
)
from data_platform_connectors.document.mongodb.capabilities import PROBE_PREFIX as PROBE_PREFIX
from data_platform_connectors.document.mongodb.capabilities import SEARCH_INDEX as SEARCH_INDEX
from data_platform_connectors.document.mongodb.capabilities import (
    SEARCH_INDEX_LIMIT as SEARCH_INDEX_LIMIT,
)
from data_platform_connectors.document.mongodb.capabilities import TEXTS as TEXTS
from data_platform_connectors.document.mongodb.capabilities import VALIDATED as VALIDATED
from data_platform_connectors.document.mongodb.capabilities import VECTOR_COUNT as VECTOR_COUNT
from data_platform_connectors.document.mongodb.capabilities import VECTOR_INDEX as VECTOR_INDEX
from data_platform_connectors.document.mongodb.capabilities import VECTORS as VECTORS
from data_platform_connectors.document.mongodb.capabilities import (
    CapabilityReport as CapabilityReport,
)
from data_platform_connectors.document.mongodb.capabilities import ProbeMismatch as ProbeMismatch
from data_platform_connectors.document.mongodb.capabilities import ProbeResult as ProbeResult
from data_platform_connectors.document.mongodb.capabilities import ProbeSkipped as ProbeSkipped
from data_platform_connectors.document.mongodb.capabilities import Status as Status
from data_platform_connectors.document.mongodb.capabilities import cleanup as cleanup
from data_platform_connectors.document.mongodb.capabilities import discover as discover
from data_platform_connectors.document.mongodb.capabilities import (
    probe_aggregation as probe_aggregation,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_atlas_search as probe_atlas_search,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_change_streams as probe_change_streams,
)
from data_platform_connectors.document.mongodb.capabilities import probe_crud as probe_crud
from data_platform_connectors.document.mongodb.capabilities import (
    probe_exact_similarity as probe_exact_similarity,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_text_index as probe_text_index,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_transactions as probe_transactions,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_validation as probe_validation,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_vector_search as probe_vector_search,
)
from data_platform_connectors.document.mongodb.capabilities import (
    probe_vector_storage as probe_vector_storage,
)
from data_platform_connectors.document.mongodb.capabilities import (
    search_index_total as search_index_total,
)
from data_platform_connectors.document.mongodb.capabilities import (
    similarity_pipeline as similarity_pipeline,
)
from data_platform_connectors.document.mongodb.store import MongoDocumentStore as MongoDocumentStore
from data_platform_connectors.document.mongodb.store import MongoStoreError as MongoStoreError
from data_platform_connectors.document.mongodb.store import guard as guard
from data_platform_connectors.providers.registry import provider as provider
from data_platform_core.config.providers import Capability as Capability

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
