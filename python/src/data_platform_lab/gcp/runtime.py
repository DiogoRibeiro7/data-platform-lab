"""Deprecated alias of :mod:`data_platform_connectors.cli.google_runtime`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.cli.google_runtime as _connectors
from data_platform_connectors.cli.google_runtime import Hooks as Hooks
from data_platform_connectors.cli.google_runtime import Session as Session
from data_platform_connectors.cli.google_runtime import fail as fail
from data_platform_connectors.cli.google_runtime import run as run
from data_platform_connectors.cli.support import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.support import EXIT_DATABASE as EXIT_DATABASE
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.google import bigquery as bigquery
from data_platform_connectors.google import firestore as firestore
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.auth import Loader as Loader
from data_platform_connectors.google.auth import Transport as Transport
from data_platform_connectors.google.auth import default_request as default_request
from data_platform_connectors.google.auth import load_credentials as load_credentials
from data_platform_connectors.google.auth import verify as verify
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.project import BillingState as BillingState
from data_platform_connectors.google.project import enforce_billing as enforce_billing
from data_platform_connectors.google.project import read_billing as read_billing
from data_platform_connectors.google.settings import BigQuerySettings as BigQuerySettings
from data_platform_connectors.google.settings import FirestoreSettings as FirestoreSettings
from data_platform_connectors.google.settings import GcpProject as GcpProject
from data_platform_core.config.errors import ConfigurationError as ConfigurationError
from data_platform_core.tables import PublicationError as PublicationError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
