"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.publish_evidence`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.ons_pay.publish_evidence as _pipelines
from data_platform_core.manifest import validate_manifest as validate_manifest
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationArchive as PublicationArchive,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationEvidence as PublicationEvidence,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationEvidenceError as PublicationEvidenceError,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_attempt_id as validate_attempt_id,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_publication_selection as validate_publication_selection,
)
from data_platform_pipelines.ons_pay.publish_evidence import (
    validate_target_id as validate_target_id,
)

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
