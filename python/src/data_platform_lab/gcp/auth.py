"""Deprecated alias of :mod:`data_platform_connectors.google.auth`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.auth as _connectors
from data_platform_connectors.google.auth import SCOPES as SCOPES
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.auth import CredentialKind as CredentialKind
from data_platform_connectors.google.auth import CredentialPolicyError as CredentialPolicyError
from data_platform_connectors.google.auth import Loader as Loader
from data_platform_connectors.google.auth import Transport as Transport
from data_platform_connectors.google.auth import classify as classify
from data_platform_connectors.google.auth import default_request as default_request
from data_platform_connectors.google.auth import load_credentials as load_credentials
from data_platform_connectors.google.auth import session_transport as session_transport
from data_platform_connectors.google.auth import verify as verify
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.settings import GcpProject as GcpProject

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
