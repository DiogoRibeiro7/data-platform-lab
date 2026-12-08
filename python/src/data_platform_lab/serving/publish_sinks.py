"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_sinks`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.publish_sinks as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.publish_plan import ProjectedRecord as ProjectedRecord
from data_platform_pipelines.ons_pay.publish_plan import PublishPlan as PublishPlan
from data_platform_pipelines.ons_pay.publish_plan import PublishPlanError as PublishPlanError
from data_platform_pipelines.ons_pay.publish_plan import TableName as TableName
from data_platform_pipelines.ons_pay.publish_plan import (
    validate_publishing_plan as validate_publishing_plan,
)
from data_platform_pipelines.ons_pay.publish_sinks import _SQL_TYPES as _SQL_TYPES
from data_platform_pipelines.ons_pay.publish_sinks import MongoCollection as MongoCollection
from data_platform_pipelines.ons_pay.publish_sinks import PostgresConnection as PostgresConnection
from data_platform_pipelines.ons_pay.publish_sinks import PostgresCursor as PostgresCursor
from data_platform_pipelines.ons_pay.publish_sinks import PublishReceipt as PublishReceipt
from data_platform_pipelines.ons_pay.publish_sinks import PublishSinkError as PublishSinkError
from data_platform_pipelines.ons_pay.publish_sinks import ReplaceResult as ReplaceResult
from data_platform_pipelines.ons_pay.publish_sinks import SinkName as SinkName
from data_platform_pipelines.ons_pay.publish_sinks import postgres_schema_sql as postgres_schema_sql
from data_platform_pipelines.ons_pay.publish_sinks import (
    postgres_service_tables as postgres_service_tables,
)
from data_platform_pipelines.ons_pay.publish_sinks import postgres_upsert_sql as postgres_upsert_sql
from data_platform_pipelines.ons_pay.publish_sinks import publish_mongodb as publish_mongodb
from data_platform_pipelines.ons_pay.publish_sinks import publish_postgres as publish_postgres
from data_platform_pipelines.serving.postgres_service import ColumnDefinition as ColumnDefinition

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
