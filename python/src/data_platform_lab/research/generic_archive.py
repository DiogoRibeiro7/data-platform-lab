"""Deprecated alias of :mod:`data_platform_lakehouse.archive.generic`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.archive.generic as _lakehouse
from data_platform_lakehouse.archive.catalogue import COLUMN_NAME as COLUMN_NAME
from data_platform_lakehouse.archive.catalogue import COMMIT as COMMIT
from data_platform_lakehouse.archive.catalogue import DATASET_ID as DATASET_ID
from data_platform_lakehouse.archive.catalogue import MAX_ARTIFACT as MAX_ARTIFACT
from data_platform_lakehouse.archive.catalogue import MAX_MANIFEST as MAX_MANIFEST
from data_platform_lakehouse.archive.catalogue import Candidate as Candidate
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import TableEntry as TableEntry
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import (
    register_manifest_parser as register_manifest_parser,
)
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.generic import _catalog_attribution as _catalog_attribution
from data_platform_lakehouse.archive.generic import from_generic as from_generic
from data_platform_lakehouse.archive.generic import parse_generic_manifest as parse_generic_manifest
from data_platform_lakehouse.archive.generic import (
    prepare_generic_manifest as prepare_generic_manifest,
)
from data_platform_lakehouse.archive.generic import register as register
from data_platform_lakehouse.archive.registry import Definition as Definition
from data_platform_lakehouse.curation.generic import Connection as Connection
from data_platform_lakehouse.curation.generic import Plan as Plan
from data_platform_lakehouse.curation.generic import read_plan as read_plan
from data_platform_lakehouse.curation.generic import validate_silver_rows as validate_silver_rows
from data_platform_lakehouse.raw.inventory import read_inventory as read_inventory

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
