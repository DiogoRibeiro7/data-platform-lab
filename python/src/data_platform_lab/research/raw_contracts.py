"""Deprecated alias of :mod:`data_platform_access.contracts.raw`.

Import that module instead: the code moved to the ``data-platform-access`` package (ADR 0004).
Importing this path binds the access module itself through ``sys.modules``, so both paths name
one module object: its classes, functions, private helpers and module globals, including any
attribute patched through either path. The explicit re-exports below are for static type
checkers. This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_access.contracts.raw as _access
from data_platform_access.contracts.raw import ContractFile as ContractFile
from data_platform_access.contracts.raw import RawContract as RawContract
from data_platform_access.contracts.raw import read_raw_contract as read_raw_contract
from data_platform_access.contracts.raw import resolve_raw_contracts as resolve_raw_contracts
from data_platform_lakehouse.raw.mirror import RawDataError as RawDataError
from data_platform_lakehouse.raw.mirror import RawPin as RawPin
from data_platform_lakehouse.raw.mirror import RawResolver as RawResolver
from data_platform_lakehouse.raw.mirror import verify_raw_stream as verify_raw_stream

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _access.__name__)
sys.modules[__name__] = _access
