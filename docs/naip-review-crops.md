# Bounded NAIP historical review crops

Use the verified receipt and stored responses from
[NAIP metadata discovery](naip-metadata-discovery.md). This operation prepares
a retrospective optical-image review, not a thermal measurement, historical
geometry approval, or a proof of publication-time availability.

The [USGS NAIP archive](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-aerial-photography-national-agriculture-imagery-program-naip)
and [USGS National Map supporting themes](https://www.usgs.gov/national-map-supporting-themes)
describe CONUS NAIP imagery as public-domain orthophotos. The
[public Planetary Computer documentation](https://planetarycomputer.microsoft.com/docs/)
describes anonymous data access, subject to throttling. Use this public
service, not a paid Azure Planetary Computer Pro deployment. Check any
item-specific restrictions and provider terms before acquisition; keep
all selections and results local. Source attribution: USDA NAIP,
distributed through Microsoft Planetary Computer.

## Review plan (offline by default)

From the platform Python directory, after running metadata discovery:

```powershell
poetry run python -m data_platform_lab.ingestion.naip_crops `
    --discovery ../data/manifests/naip-discovery.json `
    --root ../data/object-store `
    --report ../data/manifests/naip-crop-plan.json
```

The planner verifies each saved search response's bytes and query against
the receipt, parses the original STAC items and rejects incomplete or
inconsistent pages. Select the earliest acquisition year in each site's
first requested window, and the latest acquisition year in each later
window. Retain all overlapping items in each chosen year. Acquisition
dates remain separate: do not mosaic observations from different days
as though they were simultaneous. Empty windows remain empty. This
fixed reconnaissance policy is independent of downstream outcomes and
does not claim that selected images bracket a particular physical event.
The plan contains the item IDs, observation timestamps, clipped
bounding boxes and metadata hashes. STAC item identifiers are preserved
verbatim as opaque strings (nonblank, printable, at most 512 UTF-8 bytes).
They are query-encoded for rendering requests, never used as storage paths.
This supports punctuation in catalogue identifiers without changing the
request destination or accepting unbounded or control-character input. It is not a complete historical
inventory or an approved footprint.

## Acquire an explicit small batch

Review the plan before applying. Start with the first window only;
optionally add `--site LOCAL_SITE_LABEL` to restrict the batch further.

```powershell
poetry run python -m data_platform_lab.ingestion.naip_crops `
    --discovery ../data/manifests/naip-discovery.json `
    --root ../data/object-store `
    --report ../data/manifests/naip-baseline-crops.json `
    --baseline-only --apply
```

Use `--window-start YYYY-MM-DD` to select one later search window.
The maximum acquisition batch is 16 crops, each bounded to 1024 pixels
per axis and 8 MiB of response bytes. At most 128 MiB of accepted crop
payload can be retrieved in a batch. Network overhead and an overflow
probe byte are not included. Requests are sequential with a one-second
delay, a 60-second socket timeout and no redirect or retry. A larger
plan may be inspected offline but must be split before applying.

The code uses the anonymous public Data API's single-item GeoJSON crop
endpoint, `POST /api/data/v1/item/crop.tif`, rather than the original
source tile URL. The route and GeoTIFF response contract are exercised
in the provider's [open-source endpoint tests](https://github.com/microsoft/planetary-computer-apis/blob/main/pctiler/tests/endpoints/test_pg_item.py).
The request selects RGB bands of the NAIP image asset and specifies
a maximum rendered size. Only the intersection of the discovery
envelope and item bounding box is requested. Provider compatibility
with these parameters and actual selected items requires a local live
test; synthetic tests do not establish it.

Returned classic TIFF directories are checked for dimensions and the
presence of georeferencing tags. These are structural checks only:
inspect the rasters in a GIS to verify actual pixel data, projection,
transform, extent, no-data regions and suitability before any geometry
work. Downsampled review crops are not a substitute for native-resolution
imagery or original sensor assets. Bounding-box intersections do not
establish actual polygon coverage. No geometry is approved.

## Provenance and storage

Raw rendered responses (not original aerial acquisition bytes) are kept
under `raw/naip-crops/v1/<sha256>.tif` in the existing local object store.
A deterministic request identity points to a verified receipt under
`manifests/naip-crops/v1/`. Repeated identical requests reuse exact
stored bytes without another network request; corrupted entries fail
closed. Provider-rendered crops are not proof that the original item
asset was immutable. Each output report links to the discovery receipt
hash, item identity, observation timestamp, metadata response hash,
request body, retrieval time, byte count and image checksum.

The provider receives the requested item IDs and envelopes; private
site labels, reports, and raster results stay local. No credentials,
hosted execution, cloud writes or additional dependencies are required.
Keep reports and object storage in ignored local paths. Use a single
writer. A failed operation may leave successful earlier crop objects,
but will not replace the previous batch report. Check the current exit
code before using a report. A successful response does not imply
approved geometry or thermal acquisition readiness.

```powershell
poetry run pytest tests/test_naip_crops.py tests/test_naip_metadata.py -v
```
