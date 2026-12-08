"""Deprecated alias of :mod:`data_platform_core.config.environment`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.config.environment as _core
from data_platform_core.config.environment import ENV_DIRECTORY_VARIABLE as ENV_DIRECTORY_VARIABLE
from data_platform_core.config.environment import LOCAL_FILE as LOCAL_FILE
from data_platform_core.config.environment import PROCESS as PROCESS
from data_platform_core.config.environment import ROOT_MARKER as ROOT_MARKER
from data_platform_core.config.environment import SHARED_FILE as SHARED_FILE
from data_platform_core.config.environment import ResolvedSettings as ResolvedSettings
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.environment import environment_files as environment_files
from data_platform_core.config.environment import find_environment_root as find_environment_root
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.environment import present_names as present_names

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
