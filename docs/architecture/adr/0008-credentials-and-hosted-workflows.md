# ADR 0008: Credentials and hosted workflows live in the private control plane

Status: proposed · Date: 2026-12-06

## Context

Eight workflows here read secrets. Public repositories must not hold deployment identifiers, and
hosted credentials must never reach untrusted pull-request code.

## Decision

- Public repositories run only offline tests and local Docker integration tests. Their workflows
  reference no secrets and no deployment variables.
- `data-platform` (private) holds every hosted workflow, provider registration, placement
  configuration, quota threshold override and runbook. It installs the public packages by tag and
  contains no implementation of their logic.
- Hosted jobs run on `workflow_dispatch` or `schedule` from `main` only. Pull-request jobs never
  receive secrets and never publish.
- Secrets are set by name from the operator's local environment files through standard input,
  never on a command line and never read back from GitHub. Populated environment files are never
  committed, including to the private repository.
- Google Cloud uses Workload Identity Federation. Moving the workflow requires changing the
  provider's repository condition (or adding the new repository) in IAM; no service-account key is
  created.
- **One scheduler per target.** A hosted workflow moves in this order: copy to `data-platform`
  with its schedule gate off; run it there by dispatch until it passes; turn its gate on there and
  off here; disable it here; remove it here only in Phase 9.
- Private repositories on the free plan have a monthly allowance of Actions minutes. With the
  account's Actions spending limit at $0, exceeding it stops runs rather than billing. Hosted jobs stay bounded and
  scheduled weekly at most; a trusted self-hosted runner is the fallback if minutes run short.

## Consequences

- Workflows that never ran hosted here (blocker B6) are first verified here, so a failure in the
  new repository can be told apart from a pre-existing one.
- Old credentials are not revoked until the replacement workflows have passed; rotation needs are
  listed in the control plane's runbook.
