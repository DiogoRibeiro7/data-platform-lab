# ADR 0004: Compatibility layer in the lab

Status: proposed · Date: 2026-12-06

## Context

Existing imports, CLI commands, manifest formats, content-addressed paths, archive identities and
workflows must keep working throughout the migration, and pinned research must stay reproducible.

## Decision

- When a module is extracted, its lab module becomes a thin re-export of the new package (no
  logic), with a module docstring naming the replacement. The `data-platform-lab` CLI keeps every
  command and delegates to the package CLIs.
- The lab depends on the new packages by tag ([ADR 0002](0002-package-distribution.md)).
- An extraction PR is accepted only if the lab's full test suite passes unchanged against the shim,
  and, for anything that writes hashes, manifests or keys, a byte-equality test shows the new
  package produces identical bytes for the existing fixtures.
- Deprecations are listed in `docs/architecture/deprecations.md` with their replacements.
- A shim is removed only in Phase 9, after the consumers listed in the consumer inventory have been
  migrated and verified.

## Consequences

- Business logic exists in exactly one place at any time.
- Research projects pinned to historical lab commits keep working, because nothing at those commits
  changes.

## Outcome (2026-12-09)

The shims were removed in Phase 9, after `Medium-Blog`, the only consumer that imported lab
paths, moved to the packages. [deprecations.md](../deprecations.md) lists what was removed and
the replacement of every removed path. The `data-platform-lab` CLI keeps every command.
