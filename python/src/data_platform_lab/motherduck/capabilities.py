"""Deprecated alias of :mod:`data_platform_connectors.analytical.motherduck.capabilities`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

It reads the providers from the connectors provider registry, which the lab's package root
(``data_platform_lab/__init__.py``) fills with the lab's own.

The connectors module's probe-vector seed, ``VECTOR_SEED``, is neutral. The lab's own,
``dpl-motherduck``, is set on it by the lab's package root (``data_platform_lab/__init__.py``),
so the lab's probe vectors hold on either path.
"""

import sys

import data_platform_connectors.analytical.motherduck.capabilities as _connectors
from data_platform_connectors import vector as vector
from data_platform_connectors.analytical.engine import AnalyticalEngine as AnalyticalEngine
from data_platform_connectors.analytical.engine import AnalyticalError as AnalyticalError
from data_platform_connectors.analytical.engine import Policy as Policy
from data_platform_connectors.analytical.engine import quote as quote
from data_platform_connectors.analytical.motherduck.capabilities import DIMENSIONS as DIMENSIONS
from data_platform_connectors.analytical.motherduck.capabilities import DOCUMENTS as DOCUMENTS
from data_platform_connectors.analytical.motherduck.capabilities import EVENTS as EVENTS
from data_platform_connectors.analytical.motherduck.capabilities import FACT_ROWS as FACT_ROWS
from data_platform_connectors.analytical.motherduck.capabilities import FACTS as FACTS
from data_platform_connectors.analytical.motherduck.capabilities import PROBE_TABLES as PROBE_TABLES
from data_platform_connectors.analytical.motherduck.capabilities import VECTOR_COUNT as VECTOR_COUNT
from data_platform_connectors.analytical.motherduck.capabilities import VECTORS as VECTORS
from data_platform_connectors.analytical.motherduck.capabilities import (
    CapabilityReport as CapabilityReport,
)
from data_platform_connectors.analytical.motherduck.capabilities import (
    ProbeMismatch as ProbeMismatch,
)
from data_platform_connectors.analytical.motherduck.capabilities import ProbeResult as ProbeResult
from data_platform_connectors.analytical.motherduck.capabilities import Probes as Probes
from data_platform_connectors.analytical.motherduck.capabilities import Status as Status
from data_platform_connectors.analytical.motherduck.capabilities import discover as discover
from data_platform_connectors.analytical.motherduck.settings import PROVIDER_ID as PROVIDER_ID
from data_platform_connectors.analytical.motherduck.settings import (
    MotherDuckSettings as MotherDuckSettings,
)
from data_platform_connectors.providers.registry import provider as provider
from data_platform_core.config.providers import Capability as Capability

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
