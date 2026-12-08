"""Deprecated alias of :mod:`data_platform_connectors.cli.config`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.
"""

import sys

import data_platform_connectors.cli.config as _connectors
from data_platform_connectors.cli.config import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.config import main as main
from data_platform_connectors.object_storage.roles import StorageRole as StorageRole
from data_platform_connectors.object_storage.roles import describe_roles as describe_roles
from data_platform_connectors.object_storage.roles import (
    resolve_object_store as resolve_object_store,
)
from data_platform_connectors.providers.registry import PROVIDERS as PROVIDERS
from data_platform_connectors.providers.registry import assess as assess
from data_platform_connectors.providers.registry import providers_for as providers_for
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.environment import find_environment_root as find_environment_root
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.environment import present_names as present_names
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.providers import Basis as Basis
from data_platform_core.config.providers import Capability as Capability
from data_platform_core.config.providers import Measurement as Measurement

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _connectors.main()
else:
    warn_moved(__name__, _connectors.__name__)
    sys.modules[__name__] = _connectors
