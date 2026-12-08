"""Deprecated alias of :mod:`data_platform_connectors.object_storage.r2`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.object_storage.r2 as _connectors
from data_platform_connectors.object_storage.r2 import PROVIDER as PROVIDER
from data_platform_connectors.object_storage.r2 import REGION as REGION
from data_platform_connectors.object_storage.r2 import account_of as account_of
from data_platform_connectors.object_storage.r2 import endpoint_for as endpoint_for
from data_platform_connectors.object_storage.r2 import masked_endpoint as masked_endpoint
from data_platform_connectors.object_storage.r2 import valid_access_key_id as valid_access_key_id
from data_platform_connectors.object_storage.r2 import valid_account_id as valid_account_id
from data_platform_connectors.object_storage.r2 import valid_bucket as valid_bucket
from data_platform_connectors.object_storage.r2 import valid_endpoint as valid_endpoint
from data_platform_connectors.object_storage.r2 import (
    valid_secret_access_key as valid_secret_access_key,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
