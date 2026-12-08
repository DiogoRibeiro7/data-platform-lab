"""Deprecated alias of :mod:`data_platform_connectors.relational.tidb.capabilities`.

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

import data_platform_connectors.relational.tidb.capabilities as _connectors
from data_platform_connectors.providers.registry import provider as provider
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import MySQLError as MySQLError
from data_platform_connectors.relational.mysql.client import as_int as as_int
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.tidb import vector as vector
from data_platform_connectors.relational.tidb.capabilities import DIMENSIONS as DIMENSIONS
from data_platform_connectors.relational.tidb.capabilities import DOCUMENTS as DOCUMENTS
from data_platform_connectors.relational.tidb.capabilities import EVENTS as EVENTS
from data_platform_connectors.relational.tidb.capabilities import TEXTS as TEXTS
from data_platform_connectors.relational.tidb.capabilities import VECTOR_COUNT as VECTOR_COUNT
from data_platform_connectors.relational.tidb.capabilities import VECTOR_INDEX as VECTOR_INDEX
from data_platform_connectors.relational.tidb.capabilities import VECTORS as VECTORS
from data_platform_connectors.relational.tidb.capabilities import (
    CapabilityReport as CapabilityReport,
)
from data_platform_connectors.relational.tidb.capabilities import ProbeMismatch as ProbeMismatch
from data_platform_connectors.relational.tidb.capabilities import ProbeResult as ProbeResult
from data_platform_connectors.relational.tidb.capabilities import Status as Status
from data_platform_connectors.relational.tidb.capabilities import discover as discover
from data_platform_connectors.relational.tidb.capabilities import explain as explain
from data_platform_connectors.relational.tidb.capabilities import probe_columnar as probe_columnar
from data_platform_connectors.relational.tidb.capabilities import probe_full_text as probe_full_text
from data_platform_connectors.relational.tidb.capabilities import (
    probe_json_functions as probe_json_functions,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_json_storage as probe_json_storage,
)
from data_platform_connectors.relational.tidb.capabilities import probe_read_only as probe_read_only
from data_platform_connectors.relational.tidb.capabilities import (
    probe_relational as probe_relational,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_transactions as probe_transactions,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_vector_functions as probe_vector_functions,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_vector_index as probe_vector_index,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_vector_search as probe_vector_search,
)
from data_platform_connectors.relational.tidb.capabilities import (
    probe_vector_storage as probe_vector_storage,
)
from data_platform_connectors.relational.tidb.capabilities import (
    set_tiflash_replica as set_tiflash_replica,
)
from data_platform_connectors.relational.tidb.capabilities import (
    tiflash_available as tiflash_available,
)
from data_platform_connectors.relational.tidb.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_core.config.providers import Capability as Capability

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
