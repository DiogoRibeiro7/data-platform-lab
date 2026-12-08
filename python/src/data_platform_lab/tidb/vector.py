"""Deprecated alias of :mod:`data_platform_connectors.relational.tidb.vector`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.tidb.vector as _connectors
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.tidb.vector import column_type as column_type
from data_platform_connectors.relational.tidb.vector import distance_sql as distance_sql
from data_platform_connectors.relational.tidb.vector import float32 as float32
from data_platform_connectors.relational.tidb.vector import index_sql as index_sql
from data_platform_connectors.relational.tidb.vector import knn_sql as knn_sql
from data_platform_connectors.relational.tidb.vector import parse_vector as parse_vector
from data_platform_connectors.relational.tidb.vector import vector_literal as vector_literal
from data_platform_connectors.vector import MAX_DIMENSIONS as MAX_DIMENSIONS
from data_platform_connectors.vector import Distance as Distance
from data_platform_connectors.vector import Vector as Vector
from data_platform_connectors.vector import check_dimensions as check_dimensions
from data_platform_connectors.vector import cosine_distance as cosine_distance
from data_platform_connectors.vector import distance as distance
from data_platform_connectors.vector import l2_distance as l2_distance
from data_platform_connectors.vector import nearest as nearest
from data_platform_connectors.vector import synthetic_vectors as synthetic_vectors

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
