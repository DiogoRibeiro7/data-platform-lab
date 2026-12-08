"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module names each driver it imports literally (``psycopg`` or ``pymongo``), still
through ``importlib.import_module``.

Run as a script (``python -m data_platform_lab.serving.publish_cli``), this file is
``__main__`` and runs the pipelines module's ``main``; imported, this path is the pipelines
module.
"""

import sys

import data_platform_pipelines.ons_pay.publish_cli as _pipelines
from data_platform_connectors.relational.postgresql.neon import (
    NeonEnvironmentError as NeonEnvironmentError,
)
from data_platform_connectors.relational.postgresql.neon import (
    neon_connection_urls as neon_connection_urls,
)
from data_platform_core.arguments import ArgumentError as ArgumentError
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_pipelines.ons_pay.publish_cli import _ConfigurationError as _ConfigurationError
from data_platform_pipelines.ons_pay.publish_cli import (
    _neon_connection_urls as _neon_connection_urls,
)
from data_platform_pipelines.ons_pay.publish_cli import _postgres_address as _postgres_address
from data_platform_pipelines.ons_pay.publish_cli import main as main
from data_platform_pipelines.ons_pay.publish_cli import run_publication as run_publication

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
