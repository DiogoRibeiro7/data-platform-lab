"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_gate`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.publish_gate as _pipelines
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.publish_gate import AcceptedPublication as AcceptedPublication
from data_platform_pipelines.ons_pay.publish_gate import (
    PublicationAcceptanceError as PublicationAcceptanceError,
)
from data_platform_pipelines.ons_pay.publish_gate import accept_publication as accept_publication
from data_platform_pipelines.ons_pay.publish_gate import (
    publish_and_accept_mongodb as publish_and_accept_mongodb,
)
from data_platform_pipelines.ons_pay.publish_gate import (
    publish_and_accept_postgres as publish_and_accept_postgres,
)
from data_platform_pipelines.ons_pay.publish_plan import PublishPlan as PublishPlan
from data_platform_pipelines.ons_pay.publish_plan import PublishPlanError as PublishPlanError
from data_platform_pipelines.ons_pay.publish_plan import TableName as TableName
from data_platform_pipelines.ons_pay.publish_reconcile import MongoReader as MongoReader
from data_platform_pipelines.ons_pay.publish_reconcile import PostgresReader as PostgresReader
from data_platform_pipelines.ons_pay.publish_reconcile import (
    ReconciliationError as ReconciliationError,
)
from data_platform_pipelines.ons_pay.publish_reconcile import (
    ReconciliationReport as ReconciliationReport,
)
from data_platform_pipelines.ons_pay.publish_reconcile import (
    expected_sink_fingerprint as expected_sink_fingerprint,
)
from data_platform_pipelines.ons_pay.publish_reconcile import reconcile_mongodb as reconcile_mongodb
from data_platform_pipelines.ons_pay.publish_reconcile import (
    reconcile_postgres as reconcile_postgres,
)
from data_platform_pipelines.ons_pay.publish_sinks import MongoCollection as MongoCollection
from data_platform_pipelines.ons_pay.publish_sinks import PostgresConnection as PostgresConnection
from data_platform_pipelines.ons_pay.publish_sinks import PublishReceipt as PublishReceipt
from data_platform_pipelines.ons_pay.publish_sinks import SinkName as SinkName
from data_platform_pipelines.ons_pay.publish_sinks import publish_mongodb as publish_mongodb
from data_platform_pipelines.ons_pay.publish_sinks import publish_postgres as publish_postgres

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
