"""Deprecated alias of :mod:`data_platform_lakehouse.parquet.export`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

``data_platform_lab.cli.main`` still installs :func:`export_parquet` as the MotherDuck
command's Parquet exporter.
"""

import sys

import data_platform_lakehouse.parquet.export as _lakehouse
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_core.tables import PublicationError as PublicationError
from data_platform_core.tables import canonical_sha256 as canonical_sha256
from data_platform_lakehouse.parquet.export import ExportError as ExportError
from data_platform_lakehouse.parquet.export import ParquetExport as ParquetExport
from data_platform_lakehouse.parquet.export import export_parquet as export_parquet

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
