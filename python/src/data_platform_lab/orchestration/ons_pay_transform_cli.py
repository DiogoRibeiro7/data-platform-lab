"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.transform_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.orchestration.ons_pay_transform_cli``), this
file is ``__main__`` and runs the pipelines module's ``main``; imported, this path is the
pipelines module.
"""

import sys

import data_platform_pipelines.ons_pay.transform_cli as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.selection import add_s3_arguments as add_s3_arguments
from data_platform_connectors.object_storage.selection import s3_from_arguments as s3_from_arguments
from data_platform_core.arguments import ArgumentError as ArgumentError
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.ons_pay.curation import MODEL_VERSION as MODEL_VERSION
from data_platform_pipelines.ons_pay.transform import TransformBusyError as TransformBusyError
from data_platform_pipelines.ons_pay.transform import TransformError as TransformError
from data_platform_pipelines.ons_pay.transform import (
    plan_ons_pay_transform as plan_ons_pay_transform,
)
from data_platform_pipelines.ons_pay.transform import transform_ons_pay as transform_ons_pay
from data_platform_pipelines.ons_pay.transform_cli import main as main

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
