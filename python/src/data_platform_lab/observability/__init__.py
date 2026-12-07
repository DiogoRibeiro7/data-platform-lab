"""Deprecated re-export of :mod:`data_platform_core.observability`; import that package instead.

The code moved to the ``data-platform-core`` package (ADR 0004). This package stays a lab package,
not an alias, because it also holds lab modules (the ONS pay monitors); ``tracker`` and
``textfile`` here are aliases of the core modules. It re-exports the core package's names and binds
the ``tracker`` submodule, as the original package did. These names are removed from this path no
earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

from data_platform_core.observability import (
    RunMetadata,
    RunTracker,
    Timer,
    format_run_metadata,
    generate_run_id,
    metadata_to_dict,
)

from data_platform_lab.observability import tracker as tracker

__all__ = [
    "RunMetadata",
    "RunTracker",
    "Timer",
    "format_run_metadata",
    "generate_run_id",
    "metadata_to_dict",
]
