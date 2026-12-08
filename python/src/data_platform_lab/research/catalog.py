"""Deprecated alias of :mod:`data_platform_lakehouse.archive.catalogue`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.archive.catalogue as _lakehouse
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.config.extensions import RegistryError as RegistryError
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_lakehouse.archive import registry as registry
from data_platform_lakehouse.archive.catalogue import ARTIFACT_PREFIX as ARTIFACT_PREFIX
from data_platform_lakehouse.archive.catalogue import CATALOG_PREFIX as CATALOG_PREFIX
from data_platform_lakehouse.archive.catalogue import COLUMN_NAME as COLUMN_NAME
from data_platform_lakehouse.archive.catalogue import COMMIT as COMMIT
from data_platform_lakehouse.archive.catalogue import DATASET_ID as DATASET_ID
from data_platform_lakehouse.archive.catalogue import (
    GENERIC_CATALOG_PREFIX as GENERIC_CATALOG_PREFIX,
)
from data_platform_lakehouse.archive.catalogue import HASH as HASH
from data_platform_lakehouse.archive.catalogue import MAX_ARTIFACT as MAX_ARTIFACT
from data_platform_lakehouse.archive.catalogue import MAX_CATALOGUES as MAX_CATALOGUES
from data_platform_lakehouse.archive.catalogue import MAX_MANIFEST as MAX_MANIFEST
from data_platform_lakehouse.archive.catalogue import Candidate as Candidate
from data_platform_lakehouse.archive.catalogue import DataCatalog as DataCatalog
from data_platform_lakehouse.archive.catalogue import DatasetPin as DatasetPin
from data_platform_lakehouse.archive.catalogue import ManifestParser as ManifestParser
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import ResolvedDataset as ResolvedDataset
from data_platform_lakehouse.archive.catalogue import TableEntry as TableEntry
from data_platform_lakehouse.archive.catalogue import _artifact_key as _artifact_key
from data_platform_lakehouse.archive.catalogue import _catalog_key as _catalog_key
from data_platform_lakehouse.archive.catalogue import _immutable_put as _immutable_put
from data_platform_lakehouse.archive.catalogue import _read as _read
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import parse_manifest as parse_manifest
from data_platform_lakehouse.archive.catalogue import publish_catalogue as publish_catalogue
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import (
    register_manifest_parser as register_manifest_parser,
)
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.registry import Definition as Definition
from data_platform_lakehouse.archive.registry import columns as columns

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
