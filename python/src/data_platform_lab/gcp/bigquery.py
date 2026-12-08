"""Deprecated alias of :mod:`data_platform_connectors.google.bigquery`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.bigquery as _connectors
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.bigquery import (
    FREE_QUERY_BYTES_PER_MONTH as FREE_QUERY_BYTES_PER_MONTH,
)
from data_platform_connectors.google.bigquery import JOB_TIMEOUT_SECONDS as JOB_TIMEOUT_SECONDS
from data_platform_connectors.google.bigquery import MAX_ROWS as MAX_ROWS
from data_platform_connectors.google.bigquery import READ_ONLY_TYPES as READ_ONLY_TYPES
from data_platform_connectors.google.bigquery import SANDBOX_REFUSED_TYPES as SANDBOX_REFUSED_TYPES
from data_platform_connectors.google.bigquery import BigQueryAdapter as BigQueryAdapter
from data_platform_connectors.google.bigquery import ClientFactory as ClientFactory
from data_platform_connectors.google.bigquery import JobInfo as JobInfo
from data_platform_connectors.google.bigquery import Parameters as Parameters
from data_platform_connectors.google.bigquery import QueryPlan as QueryPlan
from data_platform_connectors.google.bigquery import QueryRefusedError as QueryRefusedError
from data_platform_connectors.google.bigquery import QueryResult as QueryResult
from data_platform_connectors.google.bigquery import (
    SandboxRestrictionError as SandboxRestrictionError,
)
from data_platform_connectors.google.bigquery import default_client as default_client
from data_platform_connectors.google.bigquery import table_name as table_name
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.settings import BigQuerySettings as BigQuerySettings

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
