"""Deprecated alias of :mod:`data_platform_pipelines.ons_pay.monitoring.publication_status_cli`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).

Run as a script (``python -m data_platform_lab.observability.ons_pay_publication_status_cli``),
this file is ``__main__`` and runs the pipelines module's ``main``; imported, this path is the
pipelines module.
"""

import sys

import data_platform_pipelines.ons_pay.monitoring.publication_status_cli as _pipelines
from data_platform_core.arguments import ArgumentError as ArgumentError
from data_platform_core.arguments import SafeParser as SafeParser
from data_platform_core.observability.textfile import TextfileExportError as TextfileExportError
from data_platform_core.observability.textfile import (
    write_prometheus_textfile as write_prometheus_textfile,
)
from data_platform_pipelines.ons_pay.monitoring.publication_status import (
    PublicationStatusError as PublicationStatusError,
)
from data_platform_pipelines.ons_pay.monitoring.publication_status import (
    format_publication_prometheus as format_publication_prometheus,
)
from data_platform_pipelines.ons_pay.monitoring.publication_status import (
    publication_status as publication_status,
)
from data_platform_pipelines.ons_pay.monitoring.publication_status_cli import main as main
from data_platform_pipelines.ons_pay.publish_evidence import (
    PublicationEvidenceError as PublicationEvidenceError,
)

from data_platform_lab._deprecation import warn_moved

if __name__ == "__main__":
    _pipelines.main()
else:
    warn_moved(__name__, _pipelines.__name__)
    sys.modules[__name__] = _pipelines
