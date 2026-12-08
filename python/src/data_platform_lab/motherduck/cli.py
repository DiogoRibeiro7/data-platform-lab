"""Deprecated alias of :mod:`data_platform_connectors.cli.motherduck`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.

The lab module imported ``DEFAULT_CACHE`` from the CLI support once; the connectors module reads
``support.DEFAULT_CACHE`` each time :func:`main` builds its parser, and has no such name. This
path sets it on the connectors module from the CLI support, which holds the lab's research cache
(``data_platform_lab/__init__.py``), so the name keeps the lab's value on either path.
"""

import sys

import data_platform_connectors.cli.motherduck as _connectors
from data_platform_connectors.analytical.engine import DEFAULT_POLICY as DEFAULT_POLICY
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import AnalyticalError as AnalyticalError
from data_platform_connectors.analytical.engine import Policy as Policy
from data_platform_connectors.analytical.engine import quote as quote
from data_platform_connectors.analytical.motherduck import capabilities as capabilities
from data_platform_connectors.analytical.motherduck import quota as quota
from data_platform_connectors.analytical.motherduck.account import read_account as read_account
from data_platform_connectors.analytical.motherduck.account import (
    require_account as require_account,
)
from data_platform_connectors.analytical.motherduck.publication import SOURCE_VIEW as SOURCE_VIEW
from data_platform_connectors.analytical.motherduck.publication import TablePlan as TablePlan
from data_platform_connectors.analytical.motherduck.publication import accepted as accepted
from data_platform_connectors.analytical.motherduck.publication import arrow_table as arrow_table
from data_platform_connectors.analytical.motherduck.publication import (
    latest_accepted as latest_accepted,
)
from data_platform_connectors.analytical.motherduck.publication import ledger_rows as ledger_rows
from data_platform_connectors.analytical.motherduck.publication import publish as publish
from data_platform_connectors.analytical.motherduck.publication import reconcile as reconcile
from data_platform_connectors.analytical.motherduck.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.analytical.motherduck.settings import (
    MotherDuckSettings as MotherDuckSettings,
)
from data_platform_connectors.analytical.motherduck.settings import (
    resolve_motherduck as resolve_motherduck,
)
from data_platform_connectors.analytical.motherduck.settings import resolve_target as resolve_target
from data_platform_connectors.cli.motherduck import ACCEPTED as ACCEPTED
from data_platform_connectors.cli.motherduck import MAX_ROWS as MAX_ROWS
from data_platform_connectors.cli.motherduck import QUERY_SOURCE as QUERY_SOURCE
from data_platform_connectors.cli.motherduck import TOKEN_WARNING as TOKEN_WARNING
from data_platform_connectors.cli.motherduck import EngineFactory as EngineFactory
from data_platform_connectors.cli.motherduck import ExportReport as ExportReport
from data_platform_connectors.cli.motherduck import ParquetExporter as ParquetExporter
from data_platform_connectors.cli.motherduck import default_engines as default_engines
from data_platform_connectors.cli.motherduck import export_parquet as export_parquet
from data_platform_connectors.cli.motherduck import (
    install_parquet_exporter as install_parquet_exporter,
)
from data_platform_connectors.cli.motherduck import main as main
from data_platform_connectors.cli.support import DEFAULT_CACHE as DEFAULT_CACHE
from data_platform_connectors.cli.support import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.support import EXIT_DATABASE as EXIT_DATABASE
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.cli.support import add_pin_arguments as add_pin_arguments
from data_platform_connectors.cli.support import emit as emit
from data_platform_connectors.cli.support import is_large as is_large
from data_platform_connectors.cli.support import pinned_source as pinned_source
from data_platform_connectors.providers.registry import assess as assess
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.providers import Action as Action
from data_platform_core.config.providers import gate as gate
from data_platform_core.tables import PublicationError as PublicationError

from data_platform_lab._deprecation import warn_moved

_connectors.DEFAULT_CACHE = DEFAULT_CACHE  # type: ignore[attr-defined]
warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
