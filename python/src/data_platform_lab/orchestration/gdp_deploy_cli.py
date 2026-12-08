"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.deploy_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.orchestration.gdp_deploy_cli``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.gdp_resilience.deploy_cli as _pipelines
from data_platform_pipelines.gdp_resilience.deploy import DatabaseTarget as DatabaseTarget
from data_platform_pipelines.gdp_resilience.deploy import Inputs as Inputs
from data_platform_pipelines.gdp_resilience.deploy import StorageTarget as StorageTarget
from data_platform_pipelines.gdp_resilience.deploy import deploy_database as deploy_database
from data_platform_pipelines.gdp_resilience.deploy import initialize_target as initialize_target
from data_platform_pipelines.gdp_resilience.deploy import prepare_deployment as prepare_deployment
from data_platform_pipelines.gdp_resilience.deploy import preview_sources as preview_sources
from data_platform_pipelines.gdp_resilience.deploy import (
    selected_publication as selected_publication,
)
from data_platform_pipelines.gdp_resilience.deploy_cli import main as main
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
