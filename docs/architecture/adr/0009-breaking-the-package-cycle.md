# ADR 0009: Cut the cycle inside the lab before extracting

Status: proposed · Date: 2026-12-06

## Context

The import graph has one six-package cycle and two module cycles
([dependency-graph.md](../dependency-graph.md)). Extracting packages while the cycle exists would
make the new packages import each other in both directions.

## Decision

- Cut the 25 listed edges inside `data-platform-lab` first, in small PRs, each with no behaviour
  change and the full test suite passing: 14 edges point from a lower target layer to a higher one,
  and 11 more create cycles between subpackages of one destination.
- Use dependency inversion rather than moving code twice: a definitions registry and a
  manifest-parser registry in the future lakehouse modules, injected table definitions for the
  PostgreSQL dataset service, and publish commands that receive a resolved `SourceTable`.
- Add a test to the lab that runs the cycle check against the destination map, so no new upward
  edge appears while the migration is in progress.

## Consequences

- With every cut made, the target subpackage graph is acyclic; the audit script verifies this
  over the real import graph.
- Domain modules can then move to pipelines as whole subpackages (`ons_pay`, `gdp_resilience`).
