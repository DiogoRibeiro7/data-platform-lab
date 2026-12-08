"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.compare`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports DuckDB when a comparison starts, after the pins and curated tables
are checked, not at import time, so ``duckdb`` is no longer a module attribute and this path
imports without the analytics extra.
"""

import sys

import data_platform_pipelines.ons_pay.compare as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.compare import ChangeExample as ChangeExample
from data_platform_pipelines.ons_pay.compare import ChangeType as ChangeType
from data_platform_pipelines.ons_pay.compare import ComparisonCounts as ComparisonCounts
from data_platform_pipelines.ons_pay.compare import ComparisonError as ComparisonError
from data_platform_pipelines.ons_pay.compare import ComparisonReport as ComparisonReport
from data_platform_pipelines.ons_pay.compare import JsonScalar as JsonScalar
from data_platform_pipelines.ons_pay.compare import PolicyCheck as PolicyCheck
from data_platform_pipelines.ons_pay.compare import PolicyState as PolicyState
from data_platform_pipelines.ons_pay.compare import _check_unique_grain as _check_unique_grain
from data_platform_pipelines.ons_pay.compare import (
    compare_ons_pay_vintages as compare_ons_pay_vintages,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
