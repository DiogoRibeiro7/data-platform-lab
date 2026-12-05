"""Resolve trusted raw registry pins from a private R2 mirror or offline cache."""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Callable, Mapping
from functools import cache
from pathlib import Path

from data_platform_lab.research.raw import RawDataError, RawMirror, RawPin, RawResolver
from data_platform_lab.research.raw_contracts import read_raw_contract, resolve_raw_contracts
from data_platform_lab.storage.s3 import S3BlobStore

_R2_ENDPOINT = re.compile(r"https://[0-9a-f]{32}(?:\.(?:eu|us))?\.r2\.cloudflarestorage\.com")


def open_registry_mirror(
    bucket: str | None, endpoint: str | None, settings: Mapping[str, str]
) -> S3BlobStore:
    """Construct the explicitly selected registry mirror; no ambient fallback."""
    # Mirror location is independent of the platform's curated archive.
    bucket = bucket or settings.get("DPL_MIRROR_BUCKET")
    endpoint = endpoint or settings.get("DPL_MIRROR_ENDPOINT")
    if (
        not bucket
        or re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket) is None
        or not endpoint
        or _R2_ENDPOINT.fullmatch(endpoint) is None
    ):
        raise RawDataError("Select the private R2 registry mirror explicitly.")
    key = settings.get("AWS_ACCESS_KEY_ID")
    secret = settings.get("AWS_SECRET_ACCESS_KEY")
    if not key or not secret or settings.get("AWS_SESSION_TOKEN"):
        raise RawDataError("Supply the mirror's bucket-scoped R2 key pair.")
    return S3BlobStore.from_boto3(
        bucket=bucket,
        endpoint_url=endpoint,
        region_name="auto",
        access_key_id=key,
        secret_access_key=secret,
    )


def main(argv: list[str] | None = None, *, environ: Mapping[str, str] | None = None) -> None:
    """Resolve one pin or a batch of canonical research contracts."""
    parser = argparse.ArgumentParser(prog="data-platform-lab raw-data")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--sha256")
    selection.add_argument("--contract", type=Path, action="append")
    parser.add_argument("--size-bytes", type=int)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--backend", choices=("offline", "r2"), default="offline")
    parser.add_argument("--cache-root", type=Path, default=Path.home() / ".cache/dpl/raw")
    parser.add_argument("--r2-bucket")
    parser.add_argument("--r2-endpoint")
    args = parser.parse_args(argv)
    if args.contract is not None:
        if args.workspace is None or args.size_bytes is not None:
            parser.error("--contract requires --workspace and excludes --size-bytes.")
    elif args.size_bytes is None or args.workspace is not None:
        parser.error("--sha256 requires --size-bytes and excludes --workspace.")
    settings = os.environ if environ is None else environ
    factory: Callable[[], RawMirror] | None = None
    if args.backend == "offline":
        if args.r2_bucket is not None or args.r2_endpoint is not None:
            parser.error("R2 location settings require --backend r2.")
    else:

        @cache
        def open_mirror() -> RawMirror:
            return open_registry_mirror(args.r2_bucket, args.r2_endpoint, settings)

        factory = open_mirror
    try:
        resolver = RawResolver(args.cache_root, mirror_factory=factory)
        if args.contract is not None:
            workspace = args.workspace
            assert isinstance(workspace, Path)  # Validated by argparse above.
            contracts = tuple(read_raw_contract(path) for path in args.contract)
            result = resolve_raw_contracts(resolver, contracts, workspace)
        else:
            size_bytes = args.size_bytes
            assert isinstance(size_bytes, int)  # Validated by argparse above.
            result = resolver.resolve(RawPin(args.sha256, size_bytes)).describe()
    except Exception:
        # Never echo credential-bearing SDK errors. No upstream fallback exists.
        parser.exit(1, "Raw resolution failed; check the trusted pin, cache and mirror access.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
