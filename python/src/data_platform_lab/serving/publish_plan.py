"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_plan`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports DuckDB where it reads the Gold table, not at import time, so
``duckdb`` is no longer a module attribute and this path imports without the analytics extra.
"""

import sys

import data_platform_pipelines.ons_pay.publish_plan as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.publish_plan import _NULLABLE_FIELDS as _NULLABLE_FIELDS
from data_platform_pipelines.ons_pay.publish_plan import _TABLES as _TABLES
from data_platform_pipelines.ons_pay.publish_plan import JsonScalar as JsonScalar
from data_platform_pipelines.ons_pay.publish_plan import JsonValue as JsonValue
from data_platform_pipelines.ons_pay.publish_plan import ProjectedRecord as ProjectedRecord
from data_platform_pipelines.ons_pay.publish_plan import PublishPlan as PublishPlan
from data_platform_pipelines.ons_pay.publish_plan import PublishPlanError as PublishPlanError
from data_platform_pipelines.ons_pay.publish_plan import SinkShape as SinkShape
from data_platform_pipelines.ons_pay.publish_plan import TableName as TableName
from data_platform_pipelines.ons_pay.publish_plan import _canonical_json as _canonical_json
from data_platform_pipelines.ons_pay.publish_plan import _convert_row as _convert_row
from data_platform_pipelines.ons_pay.publish_plan import _scalar as _scalar
from data_platform_pipelines.ons_pay.publish_plan import (
    plan_ons_pay_publishing as plan_ons_pay_publishing,
)
from data_platform_pipelines.ons_pay.publish_plan import (
    validate_publishing_plan as validate_publishing_plan,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
