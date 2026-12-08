"""Deprecated alias of :mod:`data_platform_access.contracts.article`.

Import that module instead: the code moved to the ``data-platform-access`` package (ADR 0004).
Importing this path binds the access module itself through ``sys.modules``, so both paths name
one module object: its classes, functions, private helpers and module globals, including any
attribute patched through either path. The explicit re-exports below are for static type
checkers. This path is removed no earlier than Phase 9 (``docs/architecture/deprecations.md``).
"""

import sys

import data_platform_access.contracts.article as _access
from data_platform_access.contracts.article import ArticleContract as ArticleContract
from data_platform_access.contracts.article import ArticleDependency as ArticleDependency
from data_platform_access.contracts.article import read_contract as read_contract
from data_platform_access.contracts.article import resolve_contract as resolve_contract
from data_platform_lakehouse.archive.catalogue import MAX_MANIFEST as MAX_MANIFEST
from data_platform_lakehouse.archive.catalogue import DataCatalog as DataCatalog
from data_platform_lakehouse.archive.catalogue import DatasetPin as DatasetPin
from data_platform_lakehouse.archive.catalogue import ResearchDataError as ResearchDataError
from data_platform_lakehouse.archive.catalogue import hash_value as hash_value
from data_platform_lakehouse.archive.catalogue import read_file as read_file
from data_platform_lakehouse.archive.catalogue import sha256 as sha256

from data_platform_lab._deprecation import warn_moved

warn_moved(__name__, _access.__name__)
sys.modules[__name__] = _access
