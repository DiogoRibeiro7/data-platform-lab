"""Deprecated alias of :mod:`data_platform_lakehouse.raw.inventory`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_lakehouse.raw.inventory as _lakehouse
from data_platform_core.storage.store import StoredObject as StoredObject
from data_platform_lakehouse.raw.inventory import Inventory as Inventory
from data_platform_lakehouse.raw.inventory import InventoryFile as InventoryFile
from data_platform_lakehouse.raw.inventory import InventoryMirror as InventoryMirror
from data_platform_lakehouse.raw.inventory import read_inventory as read_inventory
from data_platform_lakehouse.raw.inventory import reconcile as reconcile
from data_platform_lakehouse.raw.mirror import RawDataError as RawDataError
from data_platform_lakehouse.raw.mirror import RawMirror as RawMirror
from data_platform_lakehouse.raw.mirror import RawPin as RawPin
from data_platform_lakehouse.raw.mirror import verify_raw_stream as verify_raw_stream
from dataexcept import StorageError as StorageError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
