"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.silver`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.gdp_resilience.silver as _pipelines
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.gdp_resilience.bronze import REPOSITORY as REPOSITORY
from data_platform_pipelines.gdp_resilience.bronze import prepare_batch as prepare_batch
from data_platform_pipelines.gdp_resilience.bronze import read_sources as read_sources
from data_platform_pipelines.gdp_resilience.decode import A10 as A10
from data_platform_pipelines.gdp_resilience.decode import A64 as A64
from data_platform_pipelines.gdp_resilience.decode import CWON as CWON
from data_platform_pipelines.gdp_resilience.decode import EUROSTAT as EUROSTAT
from data_platform_pipelines.gdp_resilience.decode import WDI as WDI
from data_platform_pipelines.gdp_resilience.decode import RawFile as RawFile
from data_platform_pipelines.gdp_resilience.decode import Row as Row
from data_platform_pipelines.gdp_resilience.decode import SilverError as SilverError
from data_platform_pipelines.gdp_resilience.decode import eurostat_rows as eurostat_rows
from data_platform_pipelines.gdp_resilience.decode import world_bank_rows as world_bank_rows
from data_platform_pipelines.gdp_resilience.silver import EUROSTAT_COLUMNS as EUROSTAT_COLUMNS
from data_platform_pipelines.gdp_resilience.silver import EUROSTAT_KEY as EUROSTAT_KEY
from data_platform_pipelines.gdp_resilience.silver import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.gdp_resilience.silver import NULL_MARKER as NULL_MARKER
from data_platform_pipelines.gdp_resilience.silver import WORLD_BANK_COLUMNS as WORLD_BANK_COLUMNS
from data_platform_pipelines.gdp_resilience.silver import WORLD_BANK_KEY as WORLD_BANK_KEY
from data_platform_pipelines.gdp_resilience.silver import SilverArtifact as SilverArtifact
from data_platform_pipelines.gdp_resilience.silver import SilverResult as SilverResult
from data_platform_pipelines.gdp_resilience.silver import VerifiedInput as VerifiedInput
from data_platform_pipelines.gdp_resilience.silver import _connect as _connect
from data_platform_pipelines.gdp_resilience.silver import curate_silver as curate_silver
from data_platform_pipelines.gdp_resilience.silver import prepare_silver as prepare_silver
from data_platform_pipelines.gdp_resilience.silver import verified_files as verified_files
from data_platform_pipelines.gdp_resilience.silver import write_parquet as write_parquet
from data_platform_pipelines.registry.handoff import HandoffPlan as HandoffPlan
from data_platform_pipelines.registry.handoff import parse_handoff as parse_handoff

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
