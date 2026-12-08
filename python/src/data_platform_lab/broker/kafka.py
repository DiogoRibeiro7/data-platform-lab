"""Deprecated alias of :mod:`data_platform_connectors.streaming.kafka`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.streaming.kafka as _connectors
from data_platform_connectors.streaming.kafka import Factory as Factory
from data_platform_connectors.streaming.kafka import KafkaEventBroker as KafkaEventBroker
from data_platform_core.broker.store import BrokerMessage as BrokerMessage
from dataexcept import DependencyError as DependencyError
from dataexcept import OperationTimeoutError as OperationTimeoutError
from dataexcept import ServiceConnectionError as ServiceConnectionError

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
