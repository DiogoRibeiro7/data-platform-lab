"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.postgres_catalog`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports psycopg where a read connects, not at import time, so ``psycopg``
and ``Connection`` are no longer module attributes.
"""

import sys

import data_platform_pipelines.ons_pay.postgres_catalog as _pipelines
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import CuratedVintage as CuratedVintage
from data_platform_pipelines.ons_pay.catalog import QueryPage as QueryPage
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.catalog import VintageNotFound as VintageNotFound
from data_platform_pipelines.ons_pay.curation import DATASET_ID as DATASET_ID
from data_platform_pipelines.ons_pay.postgres_catalog import PostgresCatalog as PostgresCatalog
from data_platform_pipelines.ons_pay.postgres_catalog import (
    PublicationReference as PublicationReference,
)
from data_platform_pipelines.ons_pay.postgres_catalog import PublishedTable as PublishedTable
from data_platform_pipelines.ons_pay.postgres_catalog import PublishedVintage as PublishedVintage
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationArchive as PublicationArchive,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_target_id as validate_target_id,
)
from data_platform_pipelines.ons_pay.publish_plan import PublishPlan as PublishPlan
from data_platform_pipelines.ons_pay.publish_plan import TableName as TableName
from data_platform_pipelines.ons_pay.publish_plan import (
    plan_ons_pay_publishing as plan_ons_pay_publishing,
)
from data_platform_pipelines.ons_pay.publish_reconcile import (
    reconcile_postgres as reconcile_postgres,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
