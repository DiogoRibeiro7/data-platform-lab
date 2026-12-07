# ADR 0003: Extraction with provenance, without rewriting history

Status: proposed · Date: 2026-12-06

## Context

The specification asks for history-preserving extraction "where practical and safe" and forbids
rewriting Git history or carrying historical secrets or private deployment information into public
repositories. This repository's own history stays untouched in every option.

Filtering this history (`git filter-repo --path ...`) into a new repository would carry earlier
versions of each file. Earlier versions of configuration modules, docs and tests carried deployment
details (service names, run links, project details) that the target public packages must not
contain, and the extracted modules are renamed and restructured on the way out, so filtered history
would describe files that no longer exist in that form.

## Decision

- Each new repository starts with a fresh history. Its first commit adds the extracted files and a
  `PROVENANCE.md` listing, for each file, the source repository, source commit and original path.
- The full history stays available, unmodified, in `data-platform-lab`.
- Before the first push of any new repository, the exact tree is scanned with gitleaks and with a
  check for the local setting values, and the owner approves that push explicitly.
- The MIT licence and attribution of the source repository are carried over.

## Consequences

- `git blame` in a new repository starts at the extraction; the provenance file links each file
  back to its full history.
- A later decision to import filtered history is still possible for a file whose whole history is
  clean, because nothing here is irreversible.
