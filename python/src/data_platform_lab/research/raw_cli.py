"""Resolve trusted raw registry pins from a private R2 mirror or offline cache."""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Callable, Mapping
from pathlib import Path

from data_platform_lab.research.raw import RawDataError, RawMirror, RawPin, RawResolver
from data_platform_lab.storage.s3 import S3BlobStore

_R2_ENDPOINT = re.compile(
    r"https://[0-9a-f]{32}(?:\.(?:eu|us))?\.r2\.cloudflarestorage\.com"
)


def main(argv: list[str] | None = None, *, environ: Mapping[str, str] | None = None) -> None:
    """Resolve a single pinned object; no credentials are needed on cache hits."""
    parser = argparse.ArgumentParser(prog="data-platform-lab raw-data")
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--size-bytes", required=True, type=int)
    parser.add_argument("--backend", choices=("offline", "r2"), default="offline")
    parser.add_argument("--cache-root", type=Path, default=Path.home() / ".cache/dpl/raw")
    parser.add_argument("--r2-bucket")
    parser.add_argument("--r2-endpoint")
    args = parser.parse_args(argv)
    settings = os.environ if environ is None else environ
    factory: Callable[[], RawMirror] | None = None
    if args.backend == "offline":
        if args.r2_bucket is not None or args.r2_endpoint is not None:
            parser.error("R2 location settings require --backend r2.")
    else:

        def open_mirror() -> RawMirror:
            # Mirror location is independent of the platform's curated archive.
            bucket = args.r2_bucket or settings.get("DPL_MIRROR_BUCKET")
            endpoint = args.r2_endpoint or settings.get("DPL_MIRROR_ENDPOINT")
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

        factory = open_mirror
    try:
        pin = RawPin(args.sha256, args.size_bytes)
        resolved = RawResolver(args.cache_root, mirror_factory=factory).resolve(pin)
    except Exception:
        # Never echo credential-bearing SDK errors. No upstream fallback exists.
        parser.exit(1, "Raw resolution failed; check the trusted pin, cache and mirror access.\n")
    print(json.dumps(resolved.describe(), sort_keys=True))


if __name__ == "__main__":
    main()
