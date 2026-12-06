# ADR 0006: Retrieval policies and the verified cache

Status: proposed · Date: 2026-12-06

## Context

Research must read pinned data without knowing where it is stored, must work offline once data is
cached, and must never fall back silently to an upstream source, another version or an unverified
copy.

## Decision

`DataClient` resolves `(dataset, version)` through a pinned catalogue identity and applies one
retrieval policy per call:

| Policy | May read |
|---|---|
| `offline` | the verified local cache only |
| `canonical` (default) | the cache, then the location with role `canonical` |
| `local` | as `canonical`, executing any query in local DuckDB |
| `preferred` | the cache, then any location with a matching receipt, by provider health and quota |
| `remote` | an explicitly named location, executing there |
| `hybrid` | several named locations in one query, when explicitly authorised |

- No policy contacts an original source provider; acquisition is a pipelines operation.
- Every result carries the resolved catalogue identity, table hash, location, provider, policy
  and whether it came from cache.
- A failure names the policy and the locations tried. A different location is tried only when the
  policy allows it and that location has its own receipt. A different version is never tried.
- Remote operations consult the provider quota registry first: at 85% large reads are refused, at
  95% everything non-essential is refused, and unknown usage counts as unknown, not zero.

The cache generalises the existing verified Parquet cache:

- Entries are keyed by SHA-256 and verified on every read; a mismatch deletes the entry and fails.
- Writes go to a temporary file in the cache directory, are fsynced and renamed into place; an
  advisory lock per key serialises concurrent writers.
- The location comes from `DATA_PLATFORM_CACHE_DIR`, defaulting to the user cache directory.
- A size limit refuses new entries beyond it; eviction and invalidation are explicit commands.
- Raw files and curated tables live under separate prefixes.

## Consequences

- Scenarios A, H, I and J are policy tests over fixtures, with no network.
- Public research CI uses `canonical` against public locations, or `offline` with a committed cache
  seed.
