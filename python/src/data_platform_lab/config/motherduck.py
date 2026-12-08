"""Deprecated alias of :mod:`data_platform_connectors.analytical.motherduck.settings`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.analytical.motherduck.settings as _connectors
from data_platform_connectors.analytical.motherduck.settings import DATABASE as DATABASE
from data_platform_connectors.analytical.motherduck.settings import NAMES as NAMES
from data_platform_connectors.analytical.motherduck.settings import ORGANIZATION as ORGANIZATION
from data_platform_connectors.analytical.motherduck.settings import PROVIDER_FILE as PROVIDER_FILE
from data_platform_connectors.analytical.motherduck.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.analytical.motherduck.settings import SCHEMA as SCHEMA
from data_platform_connectors.analytical.motherduck.settings import (
    TEMPLATE_REFERENCES as TEMPLATE_REFERENCES,
)
from data_platform_connectors.analytical.motherduck.settings import TOKEN as TOKEN
from data_platform_connectors.analytical.motherduck.settings import URI as URI
from data_platform_connectors.analytical.motherduck.settings import (
    MotherDuckSettings as MotherDuckSettings,
)
from data_platform_connectors.analytical.motherduck.settings import TokenExpiry as TokenExpiry
from data_platform_connectors.analytical.motherduck.settings import (
    resolve_motherduck as resolve_motherduck,
)
from data_platform_connectors.analytical.motherduck.settings import resolve_target as resolve_target
from data_platform_core.config.environment import ResolvedSettings as ResolvedSettings
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.secrets import Secret as Secret

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
