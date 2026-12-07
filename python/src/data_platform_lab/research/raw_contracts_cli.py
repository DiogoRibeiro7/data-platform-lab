"""The raw-data ``--contract`` batch: Medium-Blog source contracts, registered for the CLI."""

from __future__ import annotations

from pathlib import Path

from data_platform_lab.research.raw import RawResolver
from data_platform_lab.research.raw_contracts import read_raw_contract, resolve_raw_contracts
from data_platform_lab.research.raw_extensions import register_contract_resolver


def resolve_contract_files(
    resolver: RawResolver, paths: tuple[Path, ...], workspace: Path
) -> dict[str, object]:
    """Validate every contract before resolving any, then materialise the whole batch."""
    contracts = tuple(read_raw_contract(path) for path in paths)
    return resolve_raw_contracts(resolver, contracts, workspace)


def register() -> None:
    """Register the contract batch resolver used by the raw-data CLI (idempotent)."""
    register_contract_resolver(resolve_contract_files)


register()
