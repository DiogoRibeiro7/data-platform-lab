"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.postgres_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.serving.gdp_postgres_cli``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.gdp_resilience.postgres_cli as _pipelines
from data_platform_pipelines.gdp_resilience.postgres import TABLES as TABLES
from data_platform_pipelines.gdp_resilience.postgres import initialize_schema as initialize_schema
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold
from data_platform_pipelines.gdp_resilience.postgres import (
    prepare_publication as prepare_publication,
)
from data_platform_pipelines.gdp_resilience.postgres import publish as publish
from data_platform_pipelines.gdp_resilience.postgres import schema_sha256 as schema_sha256
from data_platform_pipelines.gdp_resilience.postgres_cli import main as main

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
