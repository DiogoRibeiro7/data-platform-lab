# ADR 0001: Repository layout and dependency direction

Status: proposed · Date: 2026-12-06

## Context

`data-platform-lab` holds 196 modules (42,259 lines) that mix reusable infrastructure, provider
adapters, two research domains (ONS pay, GDP resilience) and educational exercises. Six of its
packages form one import cycle. The specification asks for separate repositories with an acyclic
dependency graph and automated boundary checks.

## Decision

Seven repositories, lowest layer first:

| Repository | Visibility | Python package | May import |
|---|---|---|---|
| `data-platform-core` | public | `data_platform_core` | standard library, minimal pure-Python dependencies |
| `data-platform-connectors` | public | `data_platform_connectors` | core; drivers as optional extras |
| `data-platform-lakehouse` | public | `data_platform_lakehouse` | core, connectors |
| `data-platform-access` | public | `data_platform_access` | core, connectors, lakehouse |
| `data-platform-pipelines` | public | `data_platform_pipelines` | core, connectors, lakehouse, access, `diogo-data-registry` |
| `data-platform` | private | none (composition only) | any public package |
| `data-platform-lab` | public | `data_platform_lab` | any public package |

`DiogoRibeiro7/data` stays the canonical registry and is not restructured.

Connectors are organised by database category (relational, analytical, document, object storage,
vector, streaming), with engine-level reuse: Neon uses the PostgreSQL connector, TiDB the MySQL
connector, R2 and Garage the S3 connector.

Every repository runs a boundary test in CI that parses its own sources and fails on an import of a
higher layer, of the private repository, or of a driver outside the extra that declares it.

## Consequences

- The cycle must be cut inside this repository before anything is extracted
  ([ADR 0009](0009-breaking-the-package-cycle.md)).
- Access never imports pipelines, so domain code cannot leak into the SDK that research projects
  install.
- There are no graph, key-value or vector-only connectors yet: the specification forbids adapters
  for unconfigured providers. Their protocols exist in core so that a later adapter is additive.
