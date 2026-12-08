"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.gold`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module reads the four Gold SQL models from its own package
(``data_platform_pipelines.gdp_resilience``, ``sql/gdp_gold_*.sql``); their bytes are the
lab's.
"""

import sys

import data_platform_pipelines.gdp_resilience.gold as _pipelines
from data_platform_pipelines.gdp_resilience.bronze import prepare_batch as prepare_batch
from data_platform_pipelines.gdp_resilience.bronze import read_sources as read_sources
from data_platform_pipelines.gdp_resilience.decode import A10 as A10
from data_platform_pipelines.gdp_resilience.decode import A64 as A64
from data_platform_pipelines.gdp_resilience.decode import CWON as CWON
from data_platform_pipelines.gdp_resilience.decode import WDI as WDI
from data_platform_pipelines.gdp_resilience.gold import HASH as HASH
from data_platform_pipelines.gdp_resilience.gold import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.gdp_resilience.gold import MODELS as MODELS
from data_platform_pipelines.gdp_resilience.gold import SILVER_COUNTS as SILVER_COUNTS
from data_platform_pipelines.gdp_resilience.gold import SILVER_VERSION as SILVER_VERSION
from data_platform_pipelines.gdp_resilience.gold import TABLE_DATASET as TABLE_DATASET
from data_platform_pipelines.gdp_resilience.gold import GoldError as GoldError
from data_platform_pipelines.gdp_resilience.gold import GoldInput as GoldInput
from data_platform_pipelines.gdp_resilience.gold import GoldPlan as GoldPlan
from data_platform_pipelines.gdp_resilience.gold import _models as _models
from data_platform_pipelines.gdp_resilience.gold import digest as digest
from data_platform_pipelines.gdp_resilience.gold import fingerprint as fingerprint
from data_platform_pipelines.gdp_resilience.gold import load_silver as load_silver
from data_platform_pipelines.gdp_resilience.gold import materialize_gold as materialize_gold
from data_platform_pipelines.gdp_resilience.gold import prepare_gold as prepare_gold
from data_platform_pipelines.gdp_resilience.silver import EUROSTAT_COLUMNS as EUROSTAT_COLUMNS
from data_platform_pipelines.gdp_resilience.silver import EUROSTAT_KEY as EUROSTAT_KEY
from data_platform_pipelines.gdp_resilience.silver import WORLD_BANK_COLUMNS as WORLD_BANK_COLUMNS
from data_platform_pipelines.gdp_resilience.silver import WORLD_BANK_KEY as WORLD_BANK_KEY

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
