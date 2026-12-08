"""Deprecated alias of :mod:`data_platform_pipelines.gdp_resilience.deploy`.

Import that module instead: the code moved to the ``data-platform-pipelines`` package (ADR
0004). Importing this path binds the pipelines module itself through ``sys.modules``, so both
paths name one module object: its classes, functions, private helpers and module globals,
including any attribute patched through either path. The explicit re-exports below are for
static type checkers. This path is removed no earlier than Phase 9
(``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_pipelines.gdp_resilience.deploy as _pipelines
from data_platform_connectors.object_storage.local import LocalBlobStore as LocalBlobStore
from data_platform_connectors.object_storage.s3 import S3BlobStore as S3BlobStore
from data_platform_core.storage.store import BlobStore as BlobStore
from data_platform_pipelines.gdp_resilience.bronze import PreparedSource as PreparedSource
from data_platform_pipelines.gdp_resilience.bronze import execute_batch as execute_batch
from data_platform_pipelines.gdp_resilience.bronze import prepare_batch as prepare_batch
from data_platform_pipelines.gdp_resilience.bronze import read_sources as read_sources
from data_platform_pipelines.gdp_resilience.decode import A10 as A10
from data_platform_pipelines.gdp_resilience.decode import A64 as A64
from data_platform_pipelines.gdp_resilience.decode import CWON as CWON
from data_platform_pipelines.gdp_resilience.decode import WDI as WDI
from data_platform_pipelines.gdp_resilience.deploy import COUNTS as COUNTS
from data_platform_pipelines.gdp_resilience.deploy import R2_ENDPOINT as R2_ENDPOINT
from data_platform_pipelines.gdp_resilience.deploy import R2_PREFIX as R2_PREFIX
from data_platform_pipelines.gdp_resilience.deploy import TOTAL_BYTES as TOTAL_BYTES
from data_platform_pipelines.gdp_resilience.deploy import DatabaseTarget as DatabaseTarget
from data_platform_pipelines.gdp_resilience.deploy import DeploymentError as DeploymentError
from data_platform_pipelines.gdp_resilience.deploy import Inputs as Inputs
from data_platform_pipelines.gdp_resilience.deploy import StorageTarget as StorageTarget
from data_platform_pipelines.gdp_resilience.deploy import _receipt_path as _receipt_path
from data_platform_pipelines.gdp_resilience.deploy import deploy_database as deploy_database
from data_platform_pipelines.gdp_resilience.deploy import initialize_target as initialize_target
from data_platform_pipelines.gdp_resilience.deploy import prepare_deployment as prepare_deployment
from data_platform_pipelines.gdp_resilience.deploy import preview_sources as preview_sources
from data_platform_pipelines.gdp_resilience.deploy import (
    selected_publication as selected_publication,
)
from data_platform_pipelines.gdp_resilience.gold import fingerprint as fingerprint
from data_platform_pipelines.gdp_resilience.gold import materialize_gold as materialize_gold
from data_platform_pipelines.gdp_resilience.gold import prepare_gold as prepare_gold
from data_platform_pipelines.gdp_resilience.postgres import SCHEMA as SCHEMA
from data_platform_pipelines.gdp_resilience.postgres import TABLES as TABLES
from data_platform_pipelines.gdp_resilience.postgres import WRITER as WRITER
from data_platform_pipelines.gdp_resilience.postgres import PublicationPlan as PublicationPlan
from data_platform_pipelines.gdp_resilience.postgres import initialize_schema as initialize_schema
from data_platform_pipelines.gdp_resilience.postgres import load_gold as load_gold
from data_platform_pipelines.gdp_resilience.postgres import (
    prepare_publication as prepare_publication,
)
from data_platform_pipelines.gdp_resilience.postgres import publish as publish
from data_platform_pipelines.gdp_resilience.postgres import verify_schema as verify_schema
from data_platform_pipelines.gdp_resilience.reader import GDPReader as GDPReader
from data_platform_pipelines.gdp_resilience.reader import require_reader as require_reader
from data_platform_pipelines.gdp_resilience.silver import curate_silver as curate_silver
from data_platform_pipelines.gdp_resilience.silver import prepare_silver as prepare_silver

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _pipelines.__name__)
sys.modules[__name__] = _pipelines
