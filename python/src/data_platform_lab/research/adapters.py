"""Deprecated alias of :mod:`data_platform_pipelines.archive.adapters`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module reads the model definitions from
``data_platform_pipelines.archive.definitions``, which re-exports the lakehouse's frozen v1
definitions and unit resolver, as ``data_platform_lab.research.definitions`` does.
"""

import sys

import data_platform_pipelines.archive.adapters as _pipelines
from data_platform_lakehouse.archive.catalogue import MAX_ARTIFACT as MAX_ARTIFACT
from data_platform_lakehouse.archive.catalogue import Candidate as Candidate
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import canonical as canonical
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import parse_manifest as parse_manifest
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import sha256 as sha256
from data_platform_lakehouse.archive.models_v1 import DEFINITIONS as DEFINITIONS
from data_platform_lakehouse.archive.registry import Definition as Definition
from data_platform_pipelines.archive.adapters import candidate as candidate
from data_platform_pipelines.archive.adapters import from_gdp as from_gdp
from data_platform_pipelines.archive.adapters import from_ons as from_ons
from data_platform_pipelines.archive.definitions import ONS as ONS
from data_platform_pipelines.archive.definitions import columns as columns
from data_platform_pipelines.gdp_resilience.deploy import Inputs as Inputs
from data_platform_pipelines.gdp_resilience.deploy import (
    selected_publication as selected_publication,
)
from data_platform_pipelines.gdp_resilience.gold import load_silver as load_silver
from data_platform_pipelines.gdp_resilience.gold import prepare_gold as prepare_gold
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
