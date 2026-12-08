"""Deprecated alias of :mod:`data_platform_lakehouse.archive.partitioned`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.archive.partitioned as _lakehouse
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_lakehouse.archive.catalogue import MAX_ARTIFACT as MAX_ARTIFACT
from data_platform_lakehouse.archive.catalogue import MAX_CATALOGUES as MAX_CATALOGUES
from data_platform_lakehouse.archive.catalogue import MAX_MANIFEST as MAX_MANIFEST
from data_platform_lakehouse.archive.catalogue import DataCatalog as DataCatalog
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import TableEntry as TableEntry
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.generic import parse_generic_manifest as parse_generic_manifest
from data_platform_lakehouse.archive.partitioned import DEFAULT_ROWS as DEFAULT_ROWS
from data_platform_lakehouse.archive.partitioned import MAX_SHARDS as MAX_SHARDS
from data_platform_lakehouse.archive.partitioned import MAX_SOURCE_BYTES as MAX_SOURCE_BYTES
from data_platform_lakehouse.archive.partitioned import PARTITION_PREFIX as PARTITION_PREFIX
from data_platform_lakehouse.archive.partitioned import PartitionCatalog as PartitionCatalog
from data_platform_lakehouse.archive.partitioned import PartitionedEntry as PartitionedEntry
from data_platform_lakehouse.archive.partitioned import Shard as Shard
from data_platform_lakehouse.archive.partitioned import parse_partitioned as parse_partitioned
from data_platform_lakehouse.archive.partitioned import prepare_partitioned as prepare_partitioned
from data_platform_lakehouse.archive.partitioned import publish_partitioned as publish_partitioned
from data_platform_lakehouse.curation.generic import Connection as Connection
from data_platform_lakehouse.curation.generic import Plan as Plan
from data_platform_lakehouse.curation.generic import Table as Table
from data_platform_lakehouse.curation.generic import validate_silver_rows as validate_silver_rows
from data_platform_lakehouse.raw.mirror import RawPin as RawPin
from data_platform_lakehouse.raw.mirror import verify_raw_stream as verify_raw_stream

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
