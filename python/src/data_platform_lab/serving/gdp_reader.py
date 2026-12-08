"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.reader`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.gdp_resilience.reader as _pipelines
from data_platform_pipelines.gdp_resilience.postgres import READER as READER
from data_platform_pipelines.gdp_resilience.postgres import SCHEMA as SCHEMA
from data_platform_pipelines.gdp_resilience.postgres import TABLES as TABLES
from data_platform_pipelines.gdp_resilience.postgres import WRITER as WRITER
from data_platform_pipelines.gdp_resilience.postgres import PublicationPlan as PublicationPlan
from data_platform_pipelines.gdp_resilience.postgres import Row as Row
from data_platform_pipelines.gdp_resilience.postgres import Scalar as Scalar
from data_platform_pipelines.gdp_resilience.postgres import VerifiedTable as VerifiedTable
from data_platform_pipelines.gdp_resilience.postgres import checked_rows as checked_rows
from data_platform_pipelines.gdp_resilience.postgres import content_sha256 as content_sha256
from data_platform_pipelines.gdp_resilience.postgres import verify_schema as verify_schema
from data_platform_pipelines.gdp_resilience.reader import GDPReader as GDPReader
from data_platform_pipelines.gdp_resilience.reader import PageQuery as PageQuery
from data_platform_pipelines.gdp_resilience.reader import ReaderError as ReaderError
from data_platform_pipelines.gdp_resilience.reader import SelectionError as SelectionError
from data_platform_pipelines.gdp_resilience.reader import VintageNotFound as VintageNotFound
from data_platform_pipelines.gdp_resilience.reader import require_reader as require_reader

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
