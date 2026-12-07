# ADR 0005: The registry stays authoritative; the catalogue adds verified placements

Status: proposed · Date: 2026-12-06

## Context

`DiogoRibeiro7/data` registers 63 canonical and 120 external datasets with source, licence,
checksums and lineage, and records consumers. This repository already publishes a
content-addressed research catalogue (`research.catalog`): an immutable manifest whose SHA-256 is
the catalogue identity, listing tables with their source pins, schema and Parquet artifact
hashes. Articles pin that identity through `article-data-v1` contracts (`catalog_sha256`).

The specification asks for one logical catalogue with several physical locations per dataset
version, each independently verified, without competing sources of truth.

## Decision

- **Source registration and provenance** stay in the registry. The platform never copies registry
  metadata; it records the registry commit and file SHA-256 it consumed, as handoffs already do.
- **The platform catalogue is the existing content-addressed catalogue**, extended in a new
  manifest version with a `locations` list per table. Existing manifest versions stay readable and
  hash exactly as before; no existing identity changes.
- **Dataset identifiers stay as they are** (for example `gdp-resilience.country_economy_year`).
  The illustrative `economics.portugal.gdp` names in the specification are not introduced.
- A **location** names a logical provider ID (`cloudflare-r2`, `neon`, `motherduck`, ...), an
  engine, a format, a role (`canonical` or `serving`) and a receipt: the publication receipt whose
  content hash (the existing `canonical_sha256` over ordered rows) equals the canonical table's.
  A serving copy without such a receipt is not listed.
- Locations never contain endpoints, buckets, hosts or account identifiers. The provider ID is
  resolved to a physical target from local settings or the private control plane.
- Adding or removing a location produces a new catalogue identity. Research pins a catalogue
  identity, so relocation never changes what a pinned project reads; moving to the new location
  is an explicit update of the pin, with the table content hash unchanged.
- The pipelines package reuses the registry's own package for handoff verification and fetch
  instead of its current re-implementation (blocker B4 decides the Python floor).

## Consequences

- Scenario G (provider relocation) is a new catalogue identity with an extra location and the same
  table hashes; research code does not change.
- The registry mirror's manifest needs a schema version before the platform reads it as a contract
  (defect D3).
