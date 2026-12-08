"""Deprecated alias of :mod:`data_platform_connectors.google.pubsub`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_connectors.google.pubsub as _connectors
from data_platform_connectors.google.auth import AdcCredentials as AdcCredentials
from data_platform_connectors.google.errors import GcpError as GcpError
from data_platform_connectors.google.errors import GcpPolicyError as GcpPolicyError
from data_platform_connectors.google.errors import guard as guard
from data_platform_connectors.google.pubsub import KEY_ATTRIBUTE as KEY_ATTRIBUTE
from data_platform_connectors.google.pubsub import MAX_MESSAGE_BYTES as MAX_MESSAGE_BYTES
from data_platform_connectors.google.pubsub import ClientsFactory as ClientsFactory
from data_platform_connectors.google.pubsub import PubSubEventBroker as PubSubEventBroker
from data_platform_connectors.google.pubsub import default_clients as default_clients
from data_platform_connectors.google.pubsub import open_broker as open_broker
from data_platform_connectors.google.settings import GcpProject as GcpProject
from data_platform_connectors.google.settings import InactiveServices as InactiveServices
from data_platform_core.broker.store import BrokerMessage as BrokerMessage

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
