"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.catalog`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports DuckDB where it queries, not at import time, so ``duckdb`` is no
longer a module attribute and this path imports without the analytics extra.
"""

import sys

import data_platform_pipelines.ons_pay.catalog as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import CuratedVintage as CuratedVintage
from data_platform_pipelines.ons_pay.catalog import ParquetArtifact as ParquetArtifact
from data_platform_pipelines.ons_pay.catalog import QueryPage as QueryPage
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.catalog import VintageNotFound as VintageNotFound
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
