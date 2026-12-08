"""Deprecated alias of :mod:`data_platform_lakehouse.raw.extensions`.

Import that module instead: the code moved to the ``data-platform-lakehouse`` package (ADR
0004). Importing this path binds the lakehouse module itself through ``sys.modules``, so
both paths name one module object: its classes, functions, private helpers and module
globals, including any attribute patched through either path, and any registry or
extension point it holds. The explicit re-exports below are for static type checkers.
This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).

The lab's package root (``data_platform_lab/__init__.py``) adds the loader that
registers the lab's contract resolver on :data:`CONTRACT_RESOLVERS`, so it lives in the
lakehouse module.
"""

import sys

import data_platform_lakehouse.raw.extensions as _lakehouse
from data_platform_core.config.extensions import ExtensionPoint as ExtensionPoint
from data_platform_core.config.extensions import RegistryError as RegistryError
from data_platform_lakehouse.raw.extensions import CONTRACT_RESOLVERS as CONTRACT_RESOLVERS
from data_platform_lakehouse.raw.extensions import ContractResolver as ContractResolver
from data_platform_lakehouse.raw.extensions import contract_resolver as contract_resolver
from data_platform_lakehouse.raw.extensions import (
    register_contract_resolver as register_contract_resolver,
)
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _lakehouse.__name__)
sys.modules[__name__] = _lakehouse
