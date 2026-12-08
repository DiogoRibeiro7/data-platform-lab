"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.api`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports FastAPI and pydantic when ``create_app`` builds the app, not at
import time, so this path imports without the serving extra; the query types, the response and
row models and ``_vintage_response`` are local to ``create_app``, and only ``create_app`` is a
module attribute. The routes, status codes, bodies and OpenAPI document are the lab's.
"""

import sys

import data_platform_pipelines.ons_pay.api as _pipelines
from data_platform_pipelines.ons_pay.api import create_app as create_app
from data_platform_pipelines.ons_pay.catalog import CatalogError as CatalogError
from data_platform_pipelines.ons_pay.catalog import CuratedCatalog as CuratedCatalog
from data_platform_pipelines.ons_pay.catalog import CuratedVintage as CuratedVintage
from data_platform_pipelines.ons_pay.catalog import VintageKey as VintageKey
from data_platform_pipelines.ons_pay.catalog import VintageNotFound as VintageNotFound
from data_platform_pipelines.ons_pay.postgres_catalog import PostgresCatalog as PostgresCatalog
from data_platform_pipelines.ons_pay.postgres_catalog import PublishedVintage as PublishedVintage
from data_platform_pipelines.ons_pay.release_store import ReleaseError as ReleaseError
from data_platform_pipelines.ons_pay.release_store import ReleaseStore as ReleaseStore

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
