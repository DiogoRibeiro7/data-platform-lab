"""Discover, archive and reuse immutable analytical data across articles."""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path

from data_platform_lab.config.environment import default_root
from data_platform_lab.config.errors import ConfigurationError
from data_platform_lab.config.object_storage import (
    CURATED_PREFIX,
    StorageRole,
    resolve_object_store,
)
from data_platform_lab.orchestration.gdp_deploy import Inputs
from data_platform_lab.research.adapters import from_gdp, from_ons
from data_platform_lab.research.catalog import (
    DataCatalog,
    DatasetPin,
    ResearchDataError,
    canonical,
    parse_manifest,
    publish_catalogue,
    sha256,
)
from data_platform_lab.research.contracts import read_contract, resolve_contract
from data_platform_lab.research.definitions import describe_models
from data_platform_lab.research.generic_archive import from_generic
from data_platform_lab.storage import BlobStore, LocalBlobStore

__all__ = ["CURATED_PREFIX", "main"]


def _store(
    args: argparse.Namespace,
    settings: Mapping[str, str],
    *,
    write: bool,
    root: Path | None = None,
    allow_legacy_credentials: bool = True,
    allow_legacy_locations: bool = True,
) -> BlobStore | None:
    """Construct an explicit archive backend, with no database or provider fallback.

    R2 reads use the ``curated-read`` role and writes the ``curated-publish`` role; see
    :mod:`data_platform_lab.config.object_storage` for names, precedence and legacy aliases.
    """
    if args.backend == "offline":
        if write:
            raise ResearchDataError("Select an explicit local or R2 archive for publication.")
        return None
    if args.backend == "local":
        if args.archive_root is None or (not write and not args.archive_root.is_dir()):
            raise ResearchDataError("Select an existing local archive for reads.")
        return LocalBlobStore(args.archive_root)
    resolved = resolve_object_store(
        StorageRole.CURATED_PUBLISH if write else StorageRole.CURATED_READ,
        environ=settings,
        root=root,
        bucket=args.r2_bucket,
        endpoint=args.r2_endpoint,
        allow_legacy_credentials=allow_legacy_credentials,
        allow_legacy_locations=allow_legacy_locations,
    )
    return resolved.open()


def main(argv: list[str] | None = None, *, environ: Mapping[str, str] | None = None) -> None:
    """Preview archival locally by default; only --apply writes an archive."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "operation",
        choices=(
            "models",
            "list",
            "search",
            "archive-gdp",
            "archive-ons",
            "archive-generic",
            "load",
            "resolve",
        ),
    )
    parser.add_argument("--backend", choices=("offline", "local", "r2"), default="offline")
    parser.add_argument("--archive-root", type=Path)
    parser.add_argument(
        "--cache-root", type=Path, default=Path.home() / ".cache/data-platform-lab/research"
    )
    parser.add_argument("--r2-bucket")
    parser.add_argument("--r2-endpoint")
    parser.add_argument("--query")
    parser.add_argument("--include-partitioned", action="store_true")
    parser.add_argument("--dataset-id")
    parser.add_argument("--catalog-sha256")
    parser.add_argument("--parquet-sha256")
    parser.add_argument("--column", action="append", default=[])
    parser.add_argument("--contract", type=Path)
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--handoff-dir", type=Path)
    parser.add_argument("--work-root", type=Path)
    parser.add_argument("--prepared-receipt", type=Path)
    parser.add_argument("--vintage-sha256")
    parser.add_argument("--registry-commit")
    parser.add_argument("--source-sha256")
    parser.add_argument("--curation-manifest-sha256")
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("--inventory-manifest", type=Path)
    parser.add_argument("--registry-catalog", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    settings = os.environ if environ is None else environ
    root = default_root(environ)
    archive_operations = ("archive-gdp", "archive-ons", "archive-generic")
    if args.include_partitioned and args.operation not in ("list", "search"):
        parser.error("--include-partitioned is only for list or search.")
    if args.apply and args.operation not in archive_operations:
        parser.error("--apply is only for verified archival operations.")
    try:
        if args.operation == "models":
            result: dict[str, object] = {"models": describe_models()}
        elif args.operation in archive_operations:
            if args.operation == "archive-gdp":
                if not all(
                    (
                        args.sources,
                        args.handoff_dir,
                        args.work_root,
                        args.prepared_receipt,
                        args.vintage_sha256,
                    )
                ):
                    parser.error("Select the exact GDP preparation receipt, workspace and vintage.")
                manifest, candidates = from_gdp(
                    Inputs(args.sources, args.handoff_dir, args.work_root.resolve()),
                    args.prepared_receipt,
                    args.vintage_sha256,
                )
            elif args.operation == "archive-ons":
                if not all((args.work_root, args.registry_commit, args.source_sha256)):
                    parser.error("Select the exact ONS curation root and registry/source pins.")
                manifest, candidates = from_ons(
                    args.work_root.resolve(),
                    args.registry_commit,
                    args.source_sha256,
                )
            else:
                if not all(
                    (
                        args.work_root,
                        args.curation_manifest_sha256,
                        args.recipe,
                        args.inventory_manifest,
                        args.registry_catalog,
                        args.registry_commit,
                    )
                ):
                    parser.error("Select the generic curation manifest and exact trusted inputs.")
                manifest, candidates = from_generic(
                    root=args.work_root,
                    manifest_sha256=args.curation_manifest_sha256,
                    recipe=args.recipe,
                    inventory_manifest=args.inventory_manifest,
                    registry_catalog=args.registry_catalog,
                    registry_commit=args.registry_commit,
                )
            raw = canonical(manifest)
            identity = sha256(raw)
            if args.apply:
                store = _store(args, settings, write=True, root=root)
                assert store is not None
                result = publish_catalogue(store, manifest, candidates)
            else:
                result = {
                    "operation": "archive_plan",
                    "writes": False,
                    "catalog_sha256": identity,
                    "vintage_sha256": manifest["vintage_sha256"],
                    "tables": [entry.describe() for entry in parse_manifest(raw, identity)],
                }
        else:
            # Validate explicit pins before opening storage or populating any cache.
            if args.operation == "resolve":
                if args.contract is None:
                    parser.error("Select an article --contract.")
                contract = read_contract(args.contract)
            elif args.operation == "load":
                if not all((args.dataset_id, args.catalog_sha256, args.parquet_sha256)):
                    parser.error("Select the exact dataset, catalogue and artifact SHA-256.")
                pin = DatasetPin(
                    args.dataset_id,
                    args.catalog_sha256,
                    args.parquet_sha256,
                    tuple(args.column),
                )
                pin.validate()
            archive = _store(args, settings, write=False, root=root)
            catalog = DataCatalog(args.cache_root, store=archive)
            if args.operation in ("list", "search"):
                if args.operation == "search" and (not args.query or not args.query.strip()):
                    parser.error("Supply a nonempty --query.")
                if args.operation == "list":
                    datasets = catalog.list()
                else:
                    datasets = catalog.search(args.query)
                discovered = [entry.describe() for entry in datasets]
                if args.include_partitioned:
                    from data_platform_lab.research.partitioned import PartitionCatalog

                    partitions = PartitionCatalog(args.cache_root, store=archive)
                    if args.operation == "list":
                        partitioned = partitions.list()
                    else:
                        partitioned = partitions.search(args.query)
                    discovered.extend(entry.describe() for entry in partitioned)
                result = {"datasets": discovered}
            elif args.operation == "load":
                result = catalog.load(pin).describe()
            else:
                result = resolve_contract(catalog, contract)
    except ConfigurationError as error:
        parser.exit(2, error.summary())
    except Exception:
        # Remote driver errors may contain credential-bearing values.
        parser.exit(
            1, "Research data operation failed; check exact pins, model and archive access.\n"
        )
    print(canonical(result).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
