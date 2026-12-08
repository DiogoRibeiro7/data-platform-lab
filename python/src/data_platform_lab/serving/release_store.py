"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.release_store`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.release_store as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.catalog import VintageNotFound as VintageNotFound
from data_platform_pipelines.ons_pay.compare import ComparisonError as ComparisonError
from data_platform_pipelines.ons_pay.compare import ComparisonReport as ComparisonReport
from data_platform_pipelines.ons_pay.compare import (
    compare_ons_pay_vintages as compare_ons_pay_vintages,
)
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.release_store import Action as Action
from data_platform_pipelines.ons_pay.release_store import ReleaseError as ReleaseError
from data_platform_pipelines.ons_pay.release_store import ReleaseEvent as ReleaseEvent
from data_platform_pipelines.ons_pay.release_store import ReleasePlan as ReleasePlan
from data_platform_pipelines.ons_pay.release_store import ReleaseState as ReleaseState
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
