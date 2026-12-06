# ADR 0007: Federated queries in a locked-down local DuckDB

Status: proposed · Date: 2026-12-06

## Context

Research needs joins across datasets held by different providers, without each project writing its
own connections, and submitted SQL must not reach files, networks or extensions.

## Decision

- Phase 1 of federation: resolve each named dataset through `DataClient` under the caller's
  policy, materialise bounded Arrow tables, register them in a fresh in-memory DuckDB connection,
  run one statement, and return Arrow plus the retrieval metadata of every input.
- Before the statement runs, the connection is locked down: external access, extension
  auto-install and auto-load are disabled, the configuration is locked, and memory, threads and
  temporary-directory size are capped.
- Only a single `SELECT` (including `WITH`) is accepted, checked with DuckDB's own parser before
  execution. Table names come from the `datasets` mapping and are quoted identifiers.
- Limits for input rows and bytes, result rows, memory, temporary disk and wall time are explicit
  arguments with conservative defaults; exceeding one fails the query.
- Projection and predicate pushdown (phase 2) push only column lists and simple comparisons whose
  semantics are identical in the remote engine, with parameterised values. There is no general
  SQL translation.

## Consequences

- Whether a registered Arrow table stays queryable with external access disabled is an assumption
  to verify with a test before this ADR is accepted.
- Scenario F uses two technologies available offline in CI (Parquet on local object storage and a
  PostgreSQL container) and a hosted pair (R2 and Neon) as an explicitly authorised run.
