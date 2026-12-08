"""Deprecated alias of :mod:`data_platform_lakehouse.archive.partitioned_cli`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.research.partitioned_cli``), this file
is ``__main__`` and runs the lakehouse module's ``main``; imported, this path is the
lakehouse module.
"""

import sys

import data_platform_lakehouse.archive.partitioned_cli as _lakehouse
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_lakehouse.archive.catalogue import MAX_ARTIFACT as MAX_ARTIFACT
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.generic import (
    prepare_generic_manifest as prepare_generic_manifest,
)
from data_platform_lakehouse.archive.partitioned import DEFAULT_ROWS as DEFAULT_ROWS
from data_platform_lakehouse.archive.partitioned import MAX_SOURCE_BYTES as MAX_SOURCE_BYTES
from data_platform_lakehouse.archive.partitioned import PartitionCatalog as PartitionCatalog
from data_platform_lakehouse.archive.partitioned import parse_partitioned as parse_partitioned
from data_platform_lakehouse.archive.partitioned import prepare_partitioned as prepare_partitioned
from data_platform_lakehouse.archive.partitioned import publish_partitioned as publish_partitioned
from data_platform_lakehouse.archive.partitioned_cli import main as main

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _lakehouse.main()
else:
    warn_moved(__name__, _lakehouse.__name__)
    sys.modules[__name__] = _lakehouse
