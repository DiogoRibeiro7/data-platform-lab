"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.reader_api`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module imports FastAPI when ``create_app`` builds the app, not at import time, so
this path imports without the serving extra; the query types ``Vintage``, ``Year``, ``Limit``
and ``Offset`` and the FastAPI names are local to ``create_app`` and no longer module
attributes. The routes, responses and errors are the lab's.
"""

import sys

import data_platform_pipelines.gdp_resilience.reader_api as _pipelines
from data_platform_pipelines.gdp_resilience.reader import GDPReader as GDPReader
from data_platform_pipelines.gdp_resilience.reader import PageQuery as PageQuery
from data_platform_pipelines.gdp_resilience.reader import ReaderError as ReaderError
from data_platform_pipelines.gdp_resilience.reader import SelectionError as SelectionError
from data_platform_pipelines.gdp_resilience.reader import VintageNotFound as VintageNotFound
from data_platform_pipelines.gdp_resilience.reader_api import TableName as TableName
from data_platform_pipelines.gdp_resilience.reader_api import create_app as create_app

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
