"""Deprecated alias of :mod:`data_platform_core.config.dotenv`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.config.dotenv as _core
from data_platform_core.config.dotenv import MAX_FILE_BYTES as MAX_FILE_BYTES
from data_platform_core.config.dotenv import is_valid_key as is_valid_key
from data_platform_core.config.dotenv import parse_dotenv as parse_dotenv
from data_platform_core.config.dotenv import read_dotenv as read_dotenv
from data_platform_core.config.dotenv import set_dotenv_values as set_dotenv_values

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
