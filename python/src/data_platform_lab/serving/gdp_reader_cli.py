"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.reader_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports FastAPI before serving, so a missing serving extra is refused with
the lab's message, as before.

Run as a script (``python -m data_platform_lab.serving.gdp_reader_cli``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.gdp_resilience.reader_cli as _pipelines
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold
from data_platform_pipelines.gdp_resilience.postgres import (
    prepare_publication as prepare_publication,
)
from data_platform_pipelines.gdp_resilience.reader import GDPReader as GDPReader
from data_platform_pipelines.gdp_resilience.reader_cli import main as main

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
