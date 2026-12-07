"""Shared pieces of the provider CLIs (tidb, mongodb, motherduck): pins, output, exit codes."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Mapping
from pathlib import Path

from data_platform_lab.publishing.source import SourceTable, source_from_catalog

EXIT_CONFIGURATION = 2
EXIT_DATABASE = 3
EXIT_REJECTED = 4
LARGE_BYTES = 64 * 1024 * 1024
LARGE_ROWS = 1_000_000
DEFAULT_CACHE = Path.home() / ".cache/data-platform-lab/research"


class Rejected(RuntimeError):
    """The request is refused for safety or failed an acceptance gate."""


def emit(payload: Mapping[str, object], output: Path | None = None) -> None:
    """Print one JSON document and optionally keep a copy (reports hold no values)."""
    text = json.dumps(payload, indent=2, sort_keys=True, default=str)
    print(text)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")


def in_github_actions(environ: Mapping[str, str] | None) -> bool:
    return (os.environ if environ is None else environ).get("GITHUB_ACTIONS") == "true"


def add_pin_arguments(parser: argparse.ArgumentParser) -> None:
    """Exact catalogue and Parquet pins; the source is never an implicit latest."""
    parser.add_argument("--dataset", required=True, help="e.g. gdp-resilience.wdi_observations")
    parser.add_argument("--catalog", required=True, help="Catalogue SHA-256 (exact pin).")
    parser.add_argument("--parquet", required=True, help="Parquet SHA-256 (exact pin).")
    parser.add_argument("--backend", choices=("r2", "cache"), default="cache")
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE)


def pinned_source(
    args: argparse.Namespace, environ: Mapping[str, str] | None, root: Path | None
) -> tuple[SourceTable, int]:
    return source_from_catalog(
        args.dataset,
        args.catalog,
        args.parquet,
        backend=args.backend,
        cache_root=args.cache_root,
        environ=environ,
        root=root,
    )


def is_large(source: SourceTable, size_bytes: int) -> bool:
    return size_bytes > LARGE_BYTES or len(source.rows) > LARGE_ROWS
