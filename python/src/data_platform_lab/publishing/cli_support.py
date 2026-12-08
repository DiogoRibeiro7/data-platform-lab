"""Deprecated alias of :mod:`data_platform_connectors.cli.support`.

Import that module instead: the code moved to the ``data-platform-connectors`` package (ADR
0004). Importing this path binds the connectors module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The connectors module's ``DEFAULT_CACHE`` is a neutral path. The lab's own research cache,
``~/.cache/data-platform-lab/research``, is set on it by the lab's package root
(``data_platform_lab/__init__.py``), so it holds on either path. The resolver that
:func:`install_source_resolver` installs is held by the connectors module; the lab's entry point
(``data_platform_lab.cli.main``) installs the research catalogue's.
"""

import sys

import data_platform_connectors.cli.support as _connectors
from data_platform_connectors.cli.support import DEFAULT_CACHE as DEFAULT_CACHE
from data_platform_connectors.cli.support import EXIT_CONFIGURATION as EXIT_CONFIGURATION
from data_platform_connectors.cli.support import EXIT_DATABASE as EXIT_DATABASE
from data_platform_connectors.cli.support import EXIT_REJECTED as EXIT_REJECTED
from data_platform_connectors.cli.support import LARGE_BYTES as LARGE_BYTES
from data_platform_connectors.cli.support import LARGE_ROWS as LARGE_ROWS
from data_platform_connectors.cli.support import Rejected as Rejected
from data_platform_connectors.cli.support import SourceResolver as SourceResolver
from data_platform_connectors.cli.support import add_pin_arguments as add_pin_arguments
from data_platform_connectors.cli.support import emit as emit
from data_platform_connectors.cli.support import in_github_actions as in_github_actions
from data_platform_connectors.cli.support import install_source_resolver as install_source_resolver
from data_platform_connectors.cli.support import is_large as is_large
from data_platform_connectors.cli.support import pinned_source as pinned_source
from data_platform_core.tables import SourceTable as SourceTable

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _connectors.__name__)
sys.modules[__name__] = _connectors
