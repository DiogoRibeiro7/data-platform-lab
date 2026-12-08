"""Deprecated alias of :mod:`data_platform_pipelines.research_refresh.cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.orchestration.research_refresh_cli``), this file
is ``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.research_refresh.cli as _pipelines
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.raw.cli import open_registry_mirror as open_registry_mirror
from data_platform_lakehouse.raw.mirror import RawMirror as RawMirror
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver
from data_platform_pipelines.research_refresh.cli import main as main
from data_platform_pipelines.research_refresh.refresh import read_job as read_job
from data_platform_pipelines.research_refresh.refresh import refresh as refresh
from data_platform_pipelines.research_refresh.refresh import verify_refresh as verify_refresh

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
