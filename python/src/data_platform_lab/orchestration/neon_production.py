"""Deprecated alias of :mod:`data_platform_pipelines.promotion.neon`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.orchestration.neon_production``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.promotion.neon as _pipelines
from data_platform_pipelines.gdp_resilience.deploy import DatabaseTarget as DatabaseTarget
from data_platform_pipelines.gdp_resilience.deploy import DeploymentError as DeploymentError
from data_platform_pipelines.gdp_resilience.deploy import Inputs as Inputs
from data_platform_pipelines.gdp_resilience.deploy import deploy_database as deploy_database
from data_platform_pipelines.gdp_resilience.deploy import (
    selected_publication as selected_publication,
)
from data_platform_pipelines.gdp_resilience.postgres import SCHEMA as SCHEMA
from data_platform_pipelines.gdp_resilience.postgres import TABLES as TABLES
from data_platform_pipelines.gdp_resilience.postgres import initialize_schema as initialize_schema
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold
from data_platform_pipelines.gdp_resilience.postgres import schema_sha256 as schema_sha256
from data_platform_pipelines.gdp_resilience.postgres import verify_schema as verify_schema
from data_platform_pipelines.gdp_resilience.reader import require_reader as require_reader
from data_platform_pipelines.ons_pay.publish_cli import run_publication as run_publication
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_attempt_id as validate_attempt_id,
)
from data_platform_pipelines.promotion.neon import GDP_TARGET as GDP_TARGET
from data_platform_pipelines.promotion.neon import ONS_TARGET as ONS_TARGET
from data_platform_pipelines.promotion.neon import _ons_plans as _ons_plans
from data_platform_pipelines.promotion.neon import _publish_ons as _publish_ons
from data_platform_pipelines.promotion.neon import main as main
from data_platform_pipelines.serving.postgres_service import ColumnDefinition as ColumnDefinition
from data_platform_pipelines.serving.postgres_service import apply_migrations as apply_migrations
from data_platform_pipelines.serving.postgres_service import preview_service as preview_service
from data_platform_pipelines.serving.postgres_service import verify_service as verify_service

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
