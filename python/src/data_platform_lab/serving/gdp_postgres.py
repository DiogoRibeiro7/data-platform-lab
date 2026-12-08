"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.postgres`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.gdp_resilience.postgres as _pipelines
from data_platform_pipelines.gdp_resilience.gold import MODELS as MODELS
from data_platform_pipelines.gdp_resilience.gold import fingerprint as fingerprint
from data_platform_pipelines.gdp_resilience.gold import prepare_gold as prepare_gold
from data_platform_pipelines.gdp_resilience.postgres import LOCK_ID as LOCK_ID
from data_platform_pipelines.gdp_resilience.postgres import PG_TYPES as PG_TYPES
from data_platform_pipelines.gdp_resilience.postgres import READER as READER
from data_platform_pipelines.gdp_resilience.postgres import SCHEMA as SCHEMA
from data_platform_pipelines.gdp_resilience.postgres import SHA256 as SHA256
from data_platform_pipelines.gdp_resilience.postgres import TABLES as TABLES
from data_platform_pipelines.gdp_resilience.postgres import WRITER as WRITER
from data_platform_pipelines.gdp_resilience.postgres import Artifact as Artifact
from data_platform_pipelines.gdp_resilience.postgres import PublicationError as PublicationError
from data_platform_pipelines.gdp_resilience.postgres import PublicationPlan as PublicationPlan
from data_platform_pipelines.gdp_resilience.postgres import Row as Row
from data_platform_pipelines.gdp_resilience.postgres import Scalar as Scalar
from data_platform_pipelines.gdp_resilience.postgres import TableSpec as TableSpec
from data_platform_pipelines.gdp_resilience.postgres import VerifiedTable as VerifiedTable
from data_platform_pipelines.gdp_resilience.postgres import checked_rows as checked_rows
from data_platform_pipelines.gdp_resilience.postgres import content_sha256 as content_sha256
from data_platform_pipelines.gdp_resilience.postgres import initialize_schema as initialize_schema
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold
from data_platform_pipelines.gdp_resilience.postgres import (
    prepare_publication as prepare_publication,
)
from data_platform_pipelines.gdp_resilience.postgres import publish as publish
from data_platform_pipelines.gdp_resilience.postgres import schema_sha256 as schema_sha256
from data_platform_pipelines.gdp_resilience.postgres import schema_statements as schema_statements
from data_platform_pipelines.gdp_resilience.postgres import verify_schema as verify_schema

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
