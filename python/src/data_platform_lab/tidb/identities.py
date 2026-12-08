"""Deprecated alias of :mod:`data_platform_connectors.relational.tidb.identities`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.relational.tidb.identities as _connectors
from data_platform_connectors.relational.mysql.client import MySQLClient as MySQLClient
from data_platform_connectors.relational.mysql.client import MySQLError as MySQLError
from data_platform_connectors.relational.mysql.client import quote_identifier as quote_identifier
from data_platform_connectors.relational.tidb.identities import PRIVILEGES as PRIVILEGES
from data_platform_connectors.relational.tidb.identities import SUFFIX as SUFFIX
from data_platform_connectors.relational.tidb.identities import IdentityOutcome as IdentityOutcome
from data_platform_connectors.relational.tidb.identities import (
    ProvisioningError as ProvisioningError,
)
from data_platform_connectors.relational.tidb.identities import (
    generate_password as generate_password,
)
from data_platform_connectors.relational.tidb.identities import (
    granted_privileges as granted_privileges,
)
from data_platform_connectors.relational.tidb.identities import provision as provision
from data_platform_connectors.relational.tidb.settings import CREDENTIALS as CREDENTIALS
from data_platform_connectors.relational.tidb.settings import TidbRole as TidbRole
from data_platform_connectors.relational.tidb.settings import TidbSettings as TidbSettings
from data_platform_connectors.relational.tidb.settings import mask_user as mask_user
from data_platform_connectors.relational.tidb.settings import user_prefix as user_prefix
from data_platform_core.config.dotenv import read_dotenv as read_dotenv
from data_platform_core.config.dotenv import set_dotenv_values as set_dotenv_values

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
