"""The research-data ``resolve`` operation: article data contracts, registered into the CLI."""

from __future__ import annotations

import argparse
from collections.abc import Callable

from data_platform_lab.research.catalog import DataCatalog
from data_platform_lab.research.cli import register_catalog_query
from data_platform_lab.research.contracts import read_contract, resolve_contract


def resolve(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> Callable[[DataCatalog], dict[str, object]]:
    """Validate the article ``--contract`` before any archive opens; then resolve its pins."""
    if args.contract is None:
        parser.error("Select an article --contract.")
    contract = read_contract(args.contract)

    def resolve_pins(catalog: DataCatalog) -> dict[str, object]:
        """Resolve every pinned dependency through the opened catalogue."""
        return resolve_contract(catalog, contract)

    return resolve_pins


def register() -> None:
    """Register ``resolve`` with the research CLI (idempotent)."""
    register_catalog_query("resolve", resolve)


register()
