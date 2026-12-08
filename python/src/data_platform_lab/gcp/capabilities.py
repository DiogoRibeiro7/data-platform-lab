"""Deprecated alias of :mod:`data_platform_connectors.google.capabilities`.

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

import data_platform_connectors.google.capabilities as _connectors
from data_platform_connectors.google.bigquery import BigQueryAdapter as BigQueryAdapter
from data_platform_connectors.google.bigquery import QueryRefusedError as QueryRefusedError
from data_platform_connectors.google.bigquery import (
    SandboxRestrictionError as SandboxRestrictionError,
)
from data_platform_connectors.google.capabilities import PROBE_COLLECTION as PROBE_COLLECTION
from data_platform_connectors.google.capabilities import TINY_CEILING as TINY_CEILING
from data_platform_connectors.google.capabilities import CapabilityReport as CapabilityReport
from data_platform_connectors.google.capabilities import ProbeMismatchError as ProbeMismatchError
from data_platform_connectors.google.capabilities import ProbeResult as ProbeResult
from data_platform_connectors.google.capabilities import Status as Status
from data_platform_connectors.google.capabilities import bigquery_probes as bigquery_probes
from data_platform_connectors.google.capabilities import firestore_probes as firestore_probes
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.firestore import FirestoreAdapter as FirestoreAdapter
from data_platform_connectors.providers.registry import provider as provider
from data_platform_core.config.providers import Capability as Capability

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
