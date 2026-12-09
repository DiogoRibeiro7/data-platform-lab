# Multi-repository architecture: Phase 0 audit

This folder records the audit that starts the move from one repository to a set of independently
versioned packages, a private control plane and this lab. It changes no code.

Audited commit: `6e7287b` on `main` (2026-12-06), and `DiogoRibeiro7/data` at `cad4ca4`.

| Page | Contents |
|---|---|
| [dependency-graph.md](dependency-graph.md) | Module and package import graph, cycles, provider coupling, and the 25 edges to cut |
| [migration-inventory.md](migration-inventory.md) | Destination and classification of every module, test, workflow, configuration file and doc |
| [infrastructure-inventory.md](infrastructure-inventory.md) | Providers, their verified status, GitHub configuration names, hosted workflows |
| [consumer-inventory.md](consumer-inventory.md) | Repositories that read registry or platform data, and how |
| [blockers.md](blockers.md) | What blocks each phase, defects found, open owner decisions |
| [adr/](adr/) | Architectural decisions 0001–0009 |

## Target

| Repository | Visibility | Role |
|---|---|---|
| `data` | public (existing) | canonical registry: sources, provenance, consumers |
| `data-platform-core` | public | contracts, protocols, configuration, validation, hashing |
| `data-platform-connectors` | public | database and storage adapters, by category, drivers as extras |
| `data-platform-lakehouse` | public | raw mirror, Silver curation, content-addressed archive, Iceberg |
| `data-platform-access` | public | `DataClient`: discovery, verified retrieval, cache, routing, federation |
| `data-platform-pipelines` | public | registry handoffs, ONS pay, GDP resilience, research refresh |
| `data-platform` | private | hosted workflows, placements, provider identities, runbooks |
| `data-platform-lab` | public (this) | exercises, demos, benchmarks (its compatibility shims were removed on 2026-12-09) |

None of the six new repositories existed on 2026-12-06.

## Size of the move

| Destination | Modules | Lines |
|---|---|---|
| core | 19 | 2,616 |
| connectors | 57 | 12,168 |
| lakehouse | 17 | 3,448 |
| access | 2 (plus the read half of `research.catalog`) | 350 |
| pipelines | 70 | 18,448 |
| stays in the lab | 31 | 5,229 |

## Baseline

Full suite on `6e7287b`, Linux, Python 3.12, all extras installed:

- `ruff check` and `ruff format --check`: clean (324 files).
- `mypy --strict` over `src/` and `scripts/`: no issues in 200 source files.
- `pytest`: 2,508 passed, 48 skipped (the skipped tests need live services), 1 failed:
  `test_ons_pay_publish_evidence.py::test_cli_new_attempt_explicitly_recovers_partial_publication`,
  which then passed 5 of 5 times on its own. On the previous `main` (`14e4bce`) the suite passed
  with 2,508 tests, and a different ONS test failed once under load on a later branch. Some ONS
  tests fail intermittently under heavy CPU load; the cause is being investigated.

Hosted baseline: the last runs from `main` of `gcp-integration`, `mongodb-atlas`,
`tidb-verification` and `registry-ingestion` (the four that have reached a hosted service) passed
on 2026-12-06.
`motherduck`, `tidb-publication`, `research-refresh` and `economic-dashboard-handoff` have never
run from `main` ([blocker B6](blockers.md)).

## Phase order

1. Cut the 25 edges here, with no behaviour change ([ADR 0009](adr/0009-breaking-the-package-cycle.md)).
2. Core, then connectors, each with compatibility shims here ([ADR 0004](adr/0004-compatibility-layer.md)).
3. Control plane: copy, verify, then switch each hosted workflow ([ADR 0008](adr/0008-credentials-and-hosted-workflows.md)).
4. Lakehouse, then access (the priority), then pipelines.
5. Federation, consumer migration, lab cleanup, final integration.

Each new repository needs the owner's explicit approval before it is created.
