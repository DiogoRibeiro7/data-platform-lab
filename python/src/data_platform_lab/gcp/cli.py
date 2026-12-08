"""Deprecated alias of :mod:`data_platform_connectors.cli.google`.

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

import data_platform_connectors.cli.google as _connectors
from data_platform_connectors.cli.google import SERVICES as SERVICES
from data_platform_connectors.cli.google import Now as Now
from data_platform_connectors.cli.google import bigquery_main as bigquery_main
from data_platform_connectors.cli.google import firestore_main as firestore_main
from data_platform_connectors.cli.google import gcp_main as gcp_main
from data_platform_connectors.cli.google import quota_gate as quota_gate
from data_platform_connectors.cli.google_runtime import Hooks as Hooks
from data_platform_connectors.cli.google_runtime import Session as Session
from data_platform_connectors.cli.google_runtime import run as run
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.cli.support import add_pin_arguments as add_pin_arguments
from data_platform_connectors.cli.support import emit as emit
from data_platform_connectors.cli.support import is_large as is_large
from data_platform_connectors.cli.support import pinned_source as pinned_source
from data_platform_connectors.document.publication import DocumentPlan as DocumentPlan
from data_platform_connectors.google import capabilities as capabilities
from data_platform_connectors.google import quota as quota
from data_platform_connectors.google.bigquery import MAX_ROWS as MAX_ROWS
from data_platform_connectors.google.firestore import MAX_BATCH as MAX_BATCH
from data_platform_connectors.google.firestore import MAX_READ as MAX_READ
from data_platform_connectors.google.firestore import OPERATORS as OPERATORS
from data_platform_connectors.google.firestore import estimated_storage as estimated_storage
from data_platform_connectors.google.project import read_project as read_project
from data_platform_connectors.google.settings import credential_like_names as credential_like_names
from data_platform_connectors.google.settings import resolve_bigquery as resolve_bigquery
from data_platform_connectors.google.settings import resolve_federation as resolve_federation
from data_platform_connectors.google.settings import resolve_firestore as resolve_firestore
from data_platform_connectors.google.settings import resolve_inactive as resolve_inactive
from data_platform_connectors.google.settings import resolve_project as resolve_project
from data_platform_connectors.providers.registry import assess as assess
from data_platform_core.config.environment import default_root as default_root
from data_platform_core.config.providers import Action as Action
from data_platform_core.config.providers import Measurement as Measurement
from data_platform_core.config.providers import gate as gate

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
