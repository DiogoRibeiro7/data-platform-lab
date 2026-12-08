"""Deprecated alias of :mod:`data_platform_lakehouse.raw.cli`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.research.raw_cli``), this file is
``__main__`` and runs the lakehouse module's ``main``, which reads the contract resolver
the lab's package root registers; imported, this path is the lakehouse module.
"""

import sys

import data_platform_lakehouse.raw.cli as _lakehouse
from data_platform_connectors.object_storage.roles import StorageRole as StorageRole
from data_platform_connectors.object_storage.roles import (
    resolve_object_store as resolve_object_store,
)
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.config.environment import default_root as default_root
from data_platform_lakehouse.raw.cli import main as main
from data_platform_lakehouse.raw.cli import open_registry_mirror as open_registry_mirror
from data_platform_lakehouse.raw.extensions import contract_resolver as contract_resolver
from data_platform_lakehouse.raw.mirror import RawMirror as RawMirror
from data_platform_lakehouse.raw.mirror import RawPin as RawPin
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _lakehouse.main()
else:
    warn_moved(__name__, _lakehouse.__name__)
    sys.modules[__name__] = _lakehouse
