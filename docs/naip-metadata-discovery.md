# Bounded NAIP STAC metadata discovery

This local-only probe discovers historical NAIP aerial scene metadata through
the [public Planetary Computer STAC API](https://planetarycomputer.microsoft.com/api/stac/v1/docs).
It does not sign, open or download image, thumbnail, or metadata assets.
No account, API key, paid compute or new package is required for catalogue
search. The underlying data-access terms and redistribution rights must be
reviewed separately before image acquisition.

The current [NAIP collection document](https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip)
declares a temporal extent of 2010 through 2025 at review time (2026-12-17);
the probe reads the current collection metadata rather than hardcoding these
dates. Its reported licence field is preserved exactly, not interpreted as
permission. Consult the [USDA NAIP programme catalogue](https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery)
and [Planetary Computer token documentation](https://planetarycomputer.microsoft.com/docs/concepts/sas/)
before any subsequent asset access.

## Local execution

Provide a private local CSV with columns `site_id,latitude,longitude`
(WGS84); additional columns are ignored. Labels remain local, but geographic
search envelopes and date ranges are sent to the public provider. Do not
place research identifiers, coordinates, scene selections or raw responses
in public commits, issue comments, workflow logs or hosted CI artifacts.

From the platform Python directory after installing existing dependencies:

```powershell
poetry run python -m data_platform_lab.ingestion.naip_metadata `
    --sites PATH_TO_LOCAL_CSV `
    --window 2016-01-01 2018-12-31 `
    --window 2019-01-01 2021-12-31 `
    --window 2022-01-01 2024-12-31 `
    --window 2025-01-01 2026-12-31 `
    --root ../data/object-store `
    --report ../data/manifests/naip-discovery.json
```

The example date ranges are illustrative and can be changed. Up to 32
site-window combinations are allowed, plus one collection metadata request.
The angular half-width defaults to 0.02 degrees (range 0.0001–0.05 degrees);
it is a discovery envelope, not a physical boundary or constant-distance
buffer. Each search requests a single page of at most 100 results. A next
link, matched count greater than the returned count, or full page marks the
search truncated. The probe never follows next links. Narrow the date
windows or envelopes if a complete inventory is needed.

Each network response has a 2 MiB limit, a 30-second socket timeout and a
one-second pre-request delay. Requests are sequential; redirects and automatic
pagination are refused. There are no automatic retries or cloud writes.
The current execution always refreshes metadata; identical validated bytes
reuse existing content-addressed objects under `raw/naip-stac/v1/`.
The receipt records exact source URLs, retrieval timestamps, byte counts,
SHA-256 identities, returned item IDs, observation timestamps, bounding boxes,
reported projection/resolution fields, and asset names (not signed URLs).
Raw pages and the private receipt stay in the Git-ignored local data
directories. A failed operation may leave validated raw pages but does not
replace the previous report; check the current exit status before using it.

## Interpret the receipt conservatively

- `catalogue_extent_status`: within, partial, or outside the current declared
  temporal extent; this does not certify local imagery coverage.
- `page_status`: page_complete or truncated. Truncated counts are lower
  bounds, not a complete scene inventory.
- `returned_items`: matching catalogue items. A complete empty page does not
  prove that the original imagery programme acquired no image.
- Item bounding boxes are checked against the requested envelope, but this
  does not establish exact polygon coverage, scene quality or facility identity.
- Acquisition timestamps do not establish original publication dates.
  Historical availability remains unverified. No geometry is approved.

The console prints aggregate search counts only. Review the ignored local
receipt for site-window details. No raster acquisition is performed.
Actual provider compatibility must be verified by a local run; tests use
synthetic responses only.

```powershell
poetry run pytest tests/test_naip_metadata.py -v
```
