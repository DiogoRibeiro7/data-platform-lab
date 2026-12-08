"""Deprecated re-export of :mod:`data_platform_core.validation`; import that package instead.

The code moved to the ``data-platform-core`` package (ADR 0004). This package stays a lab package,
not an alias, so that ``data_platform_lab.validation.rules`` and ``.runner`` keep resolving to
their own shims, which are aliases of the core modules. It re-exports the core package's names and
binds those two submodules, as the original package did. This path is removed no earlier than
Phase 9 (``docs/architecture/deprecations.md``).
"""

from data_platform_core.validation import (
    CheckResult,
    Severity,
    ValidationReport,
    check_allowed_values,
    check_date_format,
    check_no_nulls,
    check_numeric_range,
    check_required_columns,
    check_unique,
    format_report,
    run_validation,
)
from data_platform_core.validation import rules as rules
from data_platform_core.validation import runner as runner

__all__ = [
    "CheckResult",
    "Severity",
    "ValidationReport",
    "check_allowed_values",
    "check_date_format",
    "check_no_nulls",
    "check_numeric_range",
    "check_required_columns",
    "check_unique",
    "format_report",
    "run_validation",
]
