# Historical Zenodo GTFS acquisition

This source adapter supports the historical [Lisbon accessibility study](https://github.com/DiogoRibeiro7/lisbon-car-dependency), but accepts any explicitly pinned Zenodo GTFS record. It follows the existing ALFRED local object-store acquisition pattern. It does not publish to the canonical registry, R2 or a database.

## Metadata only (default)

From the platform's `python/` directory, with its normal Poetry installation:

```powershell
poetry run python -m data_platform_lab.ingestion.zenodo_gtfs_audit `
  --record-id 18829982 --filename CARRIS.zip `
  --md5 890a9ff103cef0e735e411898b57830c --target 2019-09-18
```

This checks the exact file identity against Zenodo metadata, reports the declared licence and access status, and does not download the archive or write source objects. Repeat using the IDs, filenames and MD5 pins from the [candidate register](https://github.com/DiogoRibeiro7/lisbon-car-dependency/blob/main/data/gtfs-candidates.csv).

A declared open licence does not by itself establish the rights of the original data owner. Review upstream rights, attribution and intended publication before opting in to acquisition. The TST record [18830966](https://zenodo.org/records/18830966) explicitly lists CC0, but its relevance to within-Lisbon routing must be assessed; the other records' rights are not yet independently cleared. A historical source-page capture and a collection year are not service dates.

## Explicit acquisition

Only after a record and its licence have been reviewed, repeat the metadata command with `--approved-license cc0-1.0` or `--approved-license cc-by-4.0` (matching the metadata) and `--root ../data/object-store`. No new provider credentials or paid services are required. The adapter verifies the published byte size and MD5, inspects the exact target calendar including exceptions, calculates SHA-256 and writes the original ZIP via the existing `LocalBlobStore` under `raw/zenodo/<record-id>/<sha256>/<filename>`. Repeated identical acquisition reuses the key and verifies its contents. Save the JSON report in the local manifest directory; it records source identity, target date, licence, hash and storage key.

No archive is extracted to disk. The compressed and declared expanded sizes are bounded. The calendar result counts active trip templates and routes, not actual departures, agency identity, complete stop times, valid routing topology or accessibility. GTFS frequency-based trips count once as templates. A nonzero count does not establish whole-network completeness or faithful historical service. Do not mark the study's historical coverage matrix validated on this check alone.

## Canonical publication

Once the source is reviewed, use the existing registry snapshot and handoff approval process to promote allowed bytes to canonical datasets. The local raw object is acquisition evidence, not a canonical registry entry. Never commit restricted ZIPs or use a recent schedule as a historical substitute.

## Verification

```bash
poetry run pytest -q tests/test_zenodo_gtfs_audit.py
```

Offline fixtures cover calendar exceptions, a missing service date, the explicit licence gate, source identity and content-addressed storage. No actual Zenodo archives are included in tests. Live access must be checked separately.
