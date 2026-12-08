"""Deprecated alias of :mod:`data_platform_core.validation.rules`; import that module instead.

The code moved to the ``data-platform-core`` package (ADR 0004). Importing this path binds the
core module itself through ``sys.modules``, so both paths name one module object: its classes,
functions, private helpers and module globals, including any attribute patched through either
path. The explicit re-exports below are for static type checkers. This path is removed no earlier
than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_core.validation.rules as _core
from data_platform_core.validation.rules import CheckResult as CheckResult
from data_platform_core.validation.rules import Severity as Severity
from data_platform_core.validation.rules import check_allowed_values as check_allowed_values
from data_platform_core.validation.rules import check_date_format as check_date_format
from data_platform_core.validation.rules import check_no_nulls as check_no_nulls
from data_platform_core.validation.rules import check_numeric_range as check_numeric_range
from data_platform_core.validation.rules import check_required_columns as check_required_columns
from data_platform_core.validation.rules import check_unique as check_unique
from data_platform_core.validation.rules import logger as logger

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _core.__name__)
sys.modules[__name__] = _core
