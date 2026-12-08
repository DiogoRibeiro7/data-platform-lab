"""Deprecated alias of :mod:`data_platform_connectors.relational.tidb.settings`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The connectors module has no default database. The lab's own, ``data_platform_lab``, is set on it
by the lab's package root (``data_platform_lab/__init__.py``), so it holds on either path.
"""

import sys

import data_platform_connectors.relational.tidb.settings as _connectors
from data_platform_connectors.relational.tidb.settings import CA_PATH as CA_PATH
from data_platform_connectors.relational.tidb.settings import CREDENTIALS as CREDENTIALS
from data_platform_connectors.relational.tidb.settings import DATABASE as DATABASE
from data_platform_connectors.relational.tidb.settings import DEFAULT_DATABASE as DEFAULT_DATABASE
from data_platform_connectors.relational.tidb.settings import DEFAULT_PORT as DEFAULT_PORT
from data_platform_connectors.relational.tidb.settings import HOST as HOST
from data_platform_connectors.relational.tidb.settings import LOCATION_NAMES as LOCATION_NAMES
from data_platform_connectors.relational.tidb.settings import PORT as PORT
from data_platform_connectors.relational.tidb.settings import PROVIDER_FILE as PROVIDER_FILE
from data_platform_connectors.relational.tidb.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.relational.tidb.settings import VERIFY_CERT as VERIFY_CERT
from data_platform_connectors.relational.tidb.settings import VERIFY_IDENTITY as VERIFY_IDENTITY
from data_platform_connectors.relational.tidb.settings import TidbRole as TidbRole
from data_platform_connectors.relational.tidb.settings import TidbSettings as TidbSettings
from data_platform_connectors.relational.tidb.settings import cloud_region as cloud_region
from data_platform_connectors.relational.tidb.settings import is_loopback as is_loopback
from data_platform_connectors.relational.tidb.settings import mask_user as mask_user
from data_platform_connectors.relational.tidb.settings import resolve_tidb as resolve_tidb
from data_platform_connectors.relational.tidb.settings import user_prefix as user_prefix
from data_platform_core.config.environment import load_settings as load_settings
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.config.secrets import Secret as Secret

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
