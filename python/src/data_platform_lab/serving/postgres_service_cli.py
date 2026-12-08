"""Deprecated alias of :mod:`data_platform_pipelines.serving.postgres_service_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.serving.postgres_service_cli as _pipelines
from data_platform_connectors.relational.postgresql.neon import (
    NeonEnvironmentError as NeonEnvironmentError,
)
from data_platform_core.arguments import ArgumentError as ArgumentError
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_pipelines.serving.postgres_service import (
    PostgresServiceError as PostgresServiceError,
)
from data_platform_pipelines.serving.postgres_service import apply_migrations as apply_migrations
from data_platform_pipelines.serving.postgres_service import preview_service as preview_service
from data_platform_pipelines.serving.postgres_service import verify_service as verify_service
from data_platform_pipelines.serving.postgres_service_cli import main as main

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
