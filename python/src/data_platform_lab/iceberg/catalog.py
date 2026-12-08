"""Deprecated alias of :mod:`data_platform_lakehouse.iceberg.catalog`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.iceberg.catalog as _lakehouse
from data_platform_lakehouse.iceberg.catalog import IcebergCatalogConfig as IcebergCatalogConfig
from data_platform_lakehouse.iceberg.catalog import build_catalog as build_catalog

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
