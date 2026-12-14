# Private ALFRED raw collection pins

The canonical public data registry remains authoritative for approved public
datasets. For private research, do not register the source selection, receipt,
project identifier or data in that repository. The local raw collection pin is
an operational provenance record, not a competing catalogue or public
registration.

After an offline import, capture the complete JSON receipt (including its
object inventory) in the ignored local manifests directory. From the
platform Python directory:

```powershell
New-Item -ItemType Directory -Force ../data/manifests | Out-Null
poetry run python -m data_platform_lab.ingestion.alfred_import --source PATH_TO_CACHE --root ../data/object-store --expected SNAPSHOT_COUNT |
    Set-Content -Encoding utf8 ../data/manifests/alfred-import.json
poetry run python -m data_platform_lab.ingestion.alfred_manifest --receipt ../data/manifests/alfred-import.json --root ../data/object-store --dataset-id LOCAL_DATASET_ID
```

Replace the placeholders with local values. The receipt is revalidated against
stored exact bytes, without contacting the source. Duplicate objects and
multiple envelopes for the same query are rejected. The manifest pins each
credential-free historical query, retrieval timestamp, source endpoint,
response checksum, envelope checksum and byte count. Its deterministic
SHA-256 is its version identity; replay reuses the same immutable object
under `manifests/alfred/v1/`. It does not duplicate raw data.

Keep the local identifier, receipt, manifest, and raw bytes private. The
manifest marks redistribution review as pending; this is descriptive metadata,
not an access-control mechanism or a licence decision. This CLI only uses
local storage; it never uploads, opens a serving endpoint, fetches data or
changes the canonical registry. A private cloud copy and consumer access
require separate authorization, source-terms review and verified configuration.
Use a single writer and retain the original local cache until verified migration.
