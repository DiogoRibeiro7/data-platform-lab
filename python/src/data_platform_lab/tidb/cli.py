"""Deprecated alias of :mod:`data_platform_connectors.cli.tidb`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.
"""

import sys

import data_platform_connectors.cli.tidb as _connectors
from data_platform_connectors.cli.support import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.support import EXIT_DATABASE as EXIT_DATABASE
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.cli.support import in_github_actions as in_github_actions
from data_platform_connectors.cli.support import is_large as is_large
from data_platform_connectors.cli.support import pinned_source as pinned_source
from data_platform_connectors.cli.tidb import main as main
from data_platform_connectors.providers.registry import assess as assess
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import MySQLError as MySQLError
from data_platform_connectors.relational.mysql.client import pymysql_connector as pymysql_connector
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.mysql.publication import MySQLSink as MySQLSink
from data_platform_connectors.relational.mysql.publication import MySQLVerifier as MySQLVerifier
from data_platform_connectors.relational.mysql.publication import PublicationPlan as PublicationPlan
from data_platform_connectors.relational.mysql.publication import publish as publish
from data_platform_connectors.relational.mysql.publication import verify as verify
from data_platform_connectors.relational.tidb import capabilities as capabilities
from data_platform_connectors.relational.tidb import identities as identities
from data_platform_connectors.relational.tidb import quota as quota
from data_platform_connectors.relational.tidb.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.relational.tidb.settings import TidbRole as TidbRole
from data_platform_connectors.relational.tidb.settings import resolve_tidb as resolve_tidb
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.environment import find_environment_root as find_environment_root
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.providers import Action as Action
from data_platform_core.config.providers import gate as gate
from data_platform_core.tables import PublicationError as PublicationError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
