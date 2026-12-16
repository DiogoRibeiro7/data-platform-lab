# UCL TCWall: offline research input

The authoritative external source and licensing limitations are recorded in the
[data registry](https://github.com/DiogoRibeiro7/data/blob/6f4143c138907f7dfaa6bcd68c574b8978cd2841/external/ucl-tcwall-heat-transfer/metadata.yaml).
The source is 37,139 bytes with SHA-256
`a67d15d293d6b3f9bea229fe83e8d379ae6c9503516a8411149d9cdfb6e0538c`.
The CSV has 864 five-minute observations (20–23 April 2012). The pin identifies
the bytes retrieved on 16 December 2026, not a mutable latest release.

## Prepare the shared cache

From `python/`, after installing the existing locked dependencies:

```powershell
poetry run python -m data_platform_lab.ingestion.tcwall_import --fetch
```

This explicit acquisition uses the public UCL URL only on a cache miss. An
existing authorised copy may be imported instead:

```powershell
poetry run python -m data_platform_lab.ingestion.tcwall_import --source PATH_TO_DataTCWall.csv
```

Subsequent checks are offline and require neither option:

```powershell
poetry run python -m data_platform_lab.ingestion.tcwall_import
poetry run pytest tests/test_tcwall_import.py -v
```

The module uses the released `data-platform-access` cache. Its directory is
selected by the standard `DATA_PLATFORM_RAW_CACHE` or `DATA_PLATFORM_CACHE_DIR`
settings (see the [SDK](https://github.com/DiogoRibeiro7/data-platform-access)).
The receipt includes the local path and registry provenance; keep it private.
No alternate download sources, silent replacement, cloud upload or dataset
publication are performed. The cache's verification fails closed if its entry
is corrupt. The operator must explicitly resolve corruption before retrying.

The research consumer should use the same cache environment and resolve the
pinned raw object with `RawFiles(..., policy="offline").resolve(sha256, size_bytes)`
from `data-platform-access`. It must not acquire from the original provider.
This external record does not support a canonical registry file-list contract,
which requires a real committed registry data file.

Public access was established, but CSV-specific redistribution permissions
remain unresolved. Keep the local cache private, do not commit source bytes,
and do not publish them to R2 or expose them through an API without a separate
rights review. The SDK's `canonical` cache-read policy on an explicit
acquisition miss does not confer canonical dataset or licensing status.
