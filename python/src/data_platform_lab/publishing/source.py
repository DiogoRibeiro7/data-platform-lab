"""Deprecated alias of :mod:`data_platform_lakehouse.archive.source`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

``data_platform_lab.cli.main`` still installs :func:`resolve_pinned_source` as the
provider commands' source resolver.
"""

import sys

import data_platform_lakehouse.archive.source as _lakehouse
from data_platform_connectors.object_storage.roles import StorageRole as StorageRole
from data_platform_connectors.object_storage.roles import (
    resolve_object_store as resolve_object_store,
)
from data_platform_connectors.parquet import read_parquet_rows as read_parquet_rows
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import Row as Row
from data_platform_core.tables import SourceTable as SourceTable
from data_platform_core.tables import canonical_sha256 as canonical_sha256
from data_platform_core.tables import canonical_value as canonical_value
from data_platform_lakehouse.archive.catalogue import DataCatalog as DataCatalog
from data_platform_lakehouse.archive.catalogue import DatasetPin as DatasetPin
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.source import resolve_pinned_source as resolve_pinned_source
from data_platform_lakehouse.archive.source import source_from_catalog as source_from_catalog

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
