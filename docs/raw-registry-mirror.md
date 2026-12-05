# Reuse raw registry files from R2

The canonical [data registry](https://github.com/DiogoRibeiro7/data) mirrors
its approved files into a private R2 bucket using `sha256/<digest>` keys.
The platform's raw resolver reads those existing objects without creating a
second copy in cloud storage. Use a trusted SHA-256 and exact byte count from
a canonical handoff or reviewed consumer contract. A digest alone does not
establish licensing or provenance; keep the original source contract.

The raw resolver is separate from the curated Parquet catalogue. It does not
call the upstream source or GitHub, discover new versions, upload objects,
or transform data. A cache miss with no mirror, a missing mirror object,
a size mismatch or corrupt bytes fails closed.

## CLI

From the Python environment, set `DPL_MIRROR_BUCKET` and
`DPL_MIRROR_ENDPOINT` to the actual **registry mirror** bucket and its
HTTPS R2 account endpoint. These are independent of the curated storage
settings. Supply a bucket-scoped read-only R2 key pair through
`AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Never commit credentials.

```bash
poetry run data-platform-lab raw-data \
  --backend r2 --sha256 "$FILE_SHA256" --size-bytes "$FILE_BYTES"

poetry run data-platform-lab raw-data \
  --backend offline --sha256 "$FILE_SHA256" --size-bytes "$FILE_BYTES"
```

The default shared cache is `~/.cache/dpl/raw`; select another private
directory with `--cache-root`. The output is JSON containing the verified
path, digest, byte count, mirror key and transport. Remote credentials are
not read or required on cache hits, even when R2 is selected. Cache files are
verified on every resolution, and new objects are streamed in bounded
chunks and published only after verification. Use a filesystem that supports
hard links. Corrupt cached files are not automatically replaced; investigate
and remove the affected cache entry explicitly before retrying.

## Python API

```python
from pathlib import Path

from data_platform_lab.research.raw import RawPin, RawResolver

# The pin comes from a reviewed canonical registry file record.
pin = RawPin(sha256=trusted_sha256, size_bytes=trusted_size_bytes)
result = RawResolver(Path.home() / ".cache/dpl/raw").resolve(pin)
print(result.path)
```

To enable a mirror in Python, pass a lazy factory returning the existing
`S3BlobStore` configured with the mirror bucket, no key prefix and read-only
credentials. The CLI provides the same setup. Existing cached files do not
construct the client.

This first integration resolves individual immutable raw objects. Batch
resolution of existing research `data_sources/` contracts, inventory
reconciliation, curation and deployment are separate follow-up work.
