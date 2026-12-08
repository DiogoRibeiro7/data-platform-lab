"""Deprecated alias of :mod:`data_platform_lakehouse.archive.registry`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

The ``data_platform_lakehouse.archive`` package adds the loaders of its frozen v1 model
definitions and of the schema version 2 manifest parser; the lab's package root
(``data_platform_lab/__init__.py``) adds the lab's loaders to the same extension points,
which register the same definitions and parser, and the lab's research-data operations.
"""

import sys

import data_platform_lakehouse.archive.registry as _lakehouse
from data_platform_core.config.extensions import ExtensionPoint as ExtensionPoint
from data_platform_core.config.extensions import RegistryError as RegistryError
from data_platform_lakehouse.archive.registry import COMMANDS as COMMANDS
from data_platform_lakehouse.archive.registry import MANIFEST_PARSERS as MANIFEST_PARSERS
from data_platform_lakehouse.archive.registry import MODELS as MODELS
from data_platform_lakehouse.archive.registry import Definition as Definition
from data_platform_lakehouse.archive.registry import UnitResolver as UnitResolver
from data_platform_lakehouse.archive.registry import columns as columns
from data_platform_lakehouse.archive.registry import definitions as definitions
from data_platform_lakehouse.archive.registry import register_definitions as register_definitions

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
