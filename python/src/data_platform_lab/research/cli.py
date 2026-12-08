"""Deprecated alias of :mod:`data_platform_lakehouse.archive.cli`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.research.cli``), this file is
``__main__`` and runs the lakehouse module's ``main``, which reads the operations the
lab's package root registers; imported, this path is the lakehouse module.
"""

import sys

import data_platform_lakehouse.archive.cli as _lakehouse
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.roles import CURATED_PREFIX as CURATED_PREFIX
from data_platform_connectors.object_storage.roles import StorageRole as StorageRole
from data_platform_connectors.object_storage.roles import (
    resolve_object_store as resolve_object_store,
)
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_lakehouse.archive import registry as registry
from data_platform_lakehouse.archive.catalogue import Candidate as Candidate
from data_platform_lakehouse.archive.catalogue import DataCatalog as DataCatalog
from data_platform_lakehouse.archive.catalogue import DatasetPin as DatasetPin
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import parse_manifest as parse_manifest
from data_platform_lakehouse.archive.catalogue import publish_catalogue as publish_catalogue
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.cli import ArchiveSource as ArchiveSource
from data_platform_lakehouse.archive.cli import CatalogQuery as CatalogQuery
from data_platform_lakehouse.archive.cli import Report as Report
from data_platform_lakehouse.archive.cli import _store as _store
from data_platform_lakehouse.archive.cli import main as main
from data_platform_lakehouse.archive.cli import register_archive_source as register_archive_source
from data_platform_lakehouse.archive.cli import register_catalog_query as register_catalog_query
from data_platform_lakehouse.archive.cli import register_report as register_report
from data_platform_lakehouse.archive.generic import from_generic as from_generic

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _lakehouse.main()
else:
    warn_moved(__name__, _lakehouse.__name__)
    sys.modules[__name__] = _lakehouse
