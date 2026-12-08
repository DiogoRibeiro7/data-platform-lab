"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_reconcile`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.publish_reconcile as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.publish_plan import PublishPlan as PublishPlan
from data_platform_pipelines.ons_pay.publish_plan import TableName as TableName
from data_platform_pipelines.ons_pay.publish_plan import (
    validate_publishing_plan as validate_publishing_plan,
)
from data_platform_pipelines.ons_pay.publish_reconcile import MongoCursor as MongoCursor
from data_platform_pipelines.ons_pay.publish_reconcile import MongoReader as MongoReader
from data_platform_pipelines.ons_pay.publish_reconcile import PostgresReader as PostgresReader
from data_platform_pipelines.ons_pay.publish_reconcile import PostgresRows as PostgresRows
from data_platform_pipelines.ons_pay.publish_reconcile import (
    ReconciliationError as ReconciliationError,
)
from data_platform_pipelines.ons_pay.publish_reconcile import (
    ReconciliationReadError as ReconciliationReadError,
)
from data_platform_pipelines.ons_pay.publish_reconcile import (
    ReconciliationReport as ReconciliationReport,
)
from data_platform_pipelines.ons_pay.publish_reconcile import SafeValue as SafeValue
from data_platform_pipelines.ons_pay.publish_reconcile import Snapshot as Snapshot
from data_platform_pipelines.ons_pay.publish_reconcile import (
    expected_sink_fingerprint as expected_sink_fingerprint,
)
from data_platform_pipelines.ons_pay.publish_reconcile import reconcile_mongodb as reconcile_mongodb
from data_platform_pipelines.ons_pay.publish_reconcile import (
    reconcile_postgres as reconcile_postgres,
)
from data_platform_pipelines.ons_pay.publish_sinks import SinkName as SinkName

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
