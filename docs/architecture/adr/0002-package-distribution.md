# ADR 0002: Package distribution without PyPI

Status: proposed · Date: 2026-12-06

## Context

The packages must be installable independently, reproducibly and without PyPI, and must not
depend on moving `main` branches.

## Decision

- Poetry, `src/` layout, semantic versions starting at `0.1.0`, with a lockfile committed in each
  repository.
- A release is an annotated Git tag `vX.Y.Z` on a reviewed commit of `main`, with release notes.
  CI builds the wheel and sdist for that tag and attaches them to a GitHub release in the same
  repository.
- Consumers depend on a tag and record the resolved commit in their lockfile, for example
  `data-platform-core = {git = "https://github.com/DiogoRibeiro7/data-platform-core.git", tag = "v0.1.0"}`.
- Python 3.11–3.14 for core, connectors, lakehouse and access, matching this repository's CI
  matrix. Pipelines follow [blocker B4](../blockers.md).
- Every driver is an optional extra (`postgresql`, `mysql`, `mongodb`, `duckdb`, `motherduck`,
  `bigquery`, `firestore`, `s3`, `gcs`, `kafka`, `pubsub`, `iceberg`); output formats in access
  are extras too (`pandas`, `polars`). Arrow is the one required tabular dependency of access.
- CI installs each package from its built wheel in a clean environment, once with no extras and
  once per extra, and imports it.
- Nothing is published to PyPI without the owner's explicit approval.

## Consequences

- A research project installs `data-platform-access` plus the extras it needs, never the whole
  platform.
- Breaking changes need a new minor version before 1.0 and a note in the release notes.
