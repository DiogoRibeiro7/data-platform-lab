"""Deprecated alias of :mod:`data_platform_lakehouse.curation.generic`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.curation.generic as _lakehouse
from data_platform_lakehouse.curation.generic import ADAPTED_FORMATS as ADAPTED_FORMATS
from data_platform_lakehouse.curation.generic import Column as Column
from data_platform_lakehouse.curation.generic import Connection as Connection
from data_platform_lakehouse.curation.generic import CurationError as CurationError
from data_platform_lakehouse.curation.generic import Plan as Plan
from data_platform_lakehouse.curation.generic import Table as Table
from data_platform_lakehouse.curation.generic import curate as curate
from data_platform_lakehouse.curation.generic import read_plan as read_plan
from data_platform_lakehouse.curation.generic import validate_silver_rows as validate_silver_rows
from data_platform_lakehouse.raw.inventory import Inventory as Inventory
from data_platform_lakehouse.raw.inventory import InventoryFile as InventoryFile
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
