"""Deprecated alias of :mod:`data_platform_pipelines.research_refresh.refresh`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.research_refresh.refresh as _pipelines
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_lakehouse.archive.catalogue import MAX_MANIFEST as MAX_MANIFEST
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import TableEntry as TableEntry
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import parse_manifest as parse_manifest
from data_platform_lakehouse.archive.catalogue import publish_catalogue as publish_catalogue
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.generic import from_generic as from_generic
from data_platform_lakehouse.curation.generic import Plan as Plan
from data_platform_lakehouse.curation.generic import curate as curate
from data_platform_lakehouse.curation.generic import read_plan as read_plan
from data_platform_lakehouse.raw.inventory import read_inventory as read_inventory
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver
from data_platform_pipelines.research_refresh.refresh import REFRESH_PREFIX as REFRESH_PREFIX
from data_platform_pipelines.research_refresh.refresh import RefreshJob as RefreshJob
from data_platform_pipelines.research_refresh.refresh import read_job as read_job
from data_platform_pipelines.research_refresh.refresh import refresh as refresh
from data_platform_pipelines.research_refresh.refresh import verify_refresh as verify_refresh

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
