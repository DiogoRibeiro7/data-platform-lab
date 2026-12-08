"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.decode`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.gdp_resilience.decode as _pipelines
from data_platform_pipelines.gdp_resilience.decode import A10 as A10
from data_platform_pipelines.gdp_resilience.decode import A64 as A64
from data_platform_pipelines.gdp_resilience.decode import COUNTRIES as COUNTRIES
from data_platform_pipelines.gdp_resilience.decode import CWON as CWON
from data_platform_pipelines.gdp_resilience.decode import CWON_UNITS as CWON_UNITS
from data_platform_pipelines.gdp_resilience.decode import DIMENSIONS as DIMENSIONS
from data_platform_pipelines.gdp_resilience.decode import EUROSTAT as EUROSTAT
from data_platform_pipelines.gdp_resilience.decode import MAX_CELLS as MAX_CELLS
from data_platform_pipelines.gdp_resilience.decode import WDI as WDI
from data_platform_pipelines.gdp_resilience.decode import WDI_UNITS as WDI_UNITS
from data_platform_pipelines.gdp_resilience.decode import RawFile as RawFile
from data_platform_pipelines.gdp_resilience.decode import Row as Row
from data_platform_pipelines.gdp_resilience.decode import Scalar as Scalar
from data_platform_pipelines.gdp_resilience.decode import SilverError as SilverError
from data_platform_pipelines.gdp_resilience.decode import eurostat_rows as eurostat_rows
from data_platform_pipelines.gdp_resilience.decode import world_bank_rows as world_bank_rows

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
