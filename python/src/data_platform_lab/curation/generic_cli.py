"""Deprecated alias of :mod:`data_platform_lakehouse.curation.cli`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.curation.generic_cli``), this file is
``__main__`` and runs the lakehouse module's ``main``; imported, this path is the
lakehouse module.
"""

import sys

import data_platform_lakehouse.curation.cli as _lakehouse
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_lakehouse.curation.cli import main as main
from data_platform_lakehouse.curation.generic import curate as curate
from data_platform_lakehouse.curation.generic import read_plan as read_plan
from data_platform_lakehouse.raw.cli import open_registry_mirror as open_registry_mirror
from data_platform_lakehouse.raw.inventory import read_inventory as read_inventory
from data_platform_lakehouse.raw.mirror import RawMirror as RawMirror
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _lakehouse.main()
else:
    warn_moved(__name__, _lakehouse.__name__)
    sys.modules[__name__] = _lakehouse
