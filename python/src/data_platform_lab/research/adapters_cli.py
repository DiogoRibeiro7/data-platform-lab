"""Deprecated alias of :mod:`data_platform_pipelines.archive.adapters_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

The pipelines module reads ``describe_models`` from
``data_platform_pipelines.archive.definitions``, which reports the same lakehouse v1
definitions as ``data_platform_lab.research.definitions``. The lab's package root still
registers its ``models``, ``archive-gdp`` and ``archive-ons`` operations into the lakehouse's
research-data command (``data_platform_lab/__init__.py``).
"""

import sys

import data_platform_pipelines.archive.adapters_cli as _pipelines
from data_platform_lakehouse.archive.catalogue import Candidate as Candidate
from data_platform_lakehouse.archive.cli import register_archive_source as register_archive_source
from data_platform_lakehouse.archive.cli import register_report as register_report
from data_platform_pipelines.archive.adapters import from_gdp as from_gdp
from data_platform_pipelines.archive.adapters import from_ons as from_ons
from data_platform_pipelines.archive.adapters_cli import archive_gdp as archive_gdp
from data_platform_pipelines.archive.adapters_cli import archive_ons as archive_ons
from data_platform_pipelines.archive.adapters_cli import models as models
from data_platform_pipelines.archive.adapters_cli import register as register
from data_platform_pipelines.archive.definitions import describe_models as describe_models
from data_platform_pipelines.gdp_resilience.deploy import Inputs as Inputs

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
