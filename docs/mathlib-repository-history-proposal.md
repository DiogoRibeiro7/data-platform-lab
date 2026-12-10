# Mathlib repository history: canonical source proposal

Status: **blocked on canonical registry promotion and a trusted handoff**.
This proposal records a real software-repository source and defines the intended consumer
contract for the growth and maintenance history of Mathlib, the mathematical library of the
Lean proof assistant. It does not enable ingestion, curation, PostgreSQL publication or serving.

The registry has two [external-reference records][registry-records],
`leanprover-mathlib3-git-history` and `leanprover-mathlib4-git-history`, added on branch
`source/mathlib-git-history` of `DiogoRibeiro7/data` (record the merge commit here once it
exists). Both have `storage: authoritative-upstream` and `redistribution: allowed` under
Apache-2.0. There is no canonical dataset or handoff, so no registry commit can yet be supplied
as a source pin.

## Why this source

Every source in the platform so far is a statistical table published by an agency. A large git
repository is a different kind of input: an append-only event log (one commit per merged pull
request) plus a sequence of file-tree states. It exercises what table sources cannot: deriving
facts from a history rather than reading them, identity resolution of authors who appear under
several names, separating automated actors (bots, AI systems) from people, and snapshots
defined by a commit rather than by a publication date.

## Proposed source

Proposed registry ID for a future canonical snapshot: `mathlib-repository-history-2026-11-16`
(not yet registered). Publisher: the Lean prover community.

| Property | Selected value |
| --- | --- |
| Repositories | `leanprover-community/mathlib` (Lean 3) at `65a1391a0106c9204fe45bc73a039f056558cb83`, its last commit; `leanprover-community/mathlib4` at tag `v4.36.0`, `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` |
| Coverage | 21 July 2017 to 16 November 2026: 18,245 and 36,244 first-parent commits |
| Snapshot grain | Quarter starts, 26 Lean 3 snapshots from October 2017 and 18 Lean 4 snapshots from October 2022 |
| Derived measures | Files, lines, written theorem/lemma statements, definitions, deprecation markers and `to_additive` mentions per snapshot; human, bot and AI-credited commits and distinct authors per year |
| Producer | `medium-blog/lean-mathlib-software/analysis/history.py`, which writes `analysis/tables/growth.csv` and `analysis/tables/yearly.csv` |

### Existing pins

`medium-blog/lean-mathlib-software` clones both repositories with `--filter=blob:none`, reads
history only up to the two pinned commits, and its CI recomputes every table and fails on any
difference from the committed output. Those tables are the candidate canonical bytes.

### Rights and interpretation

Apache-2.0 allows redistribution with attribution to the Mathlib community. Author names and
email addresses are personal data: the canonical snapshot must hold aggregates only, never
per-person rows, and the platform must not join it to anything that re-identifies people.

Source characteristics the platform must preserve rather than repair:

- **Counts are of written source.** Theorem counts are lines that open with `theorem` or
  `lemma`. Declarations Lean generates (for example with `to_additive`) are not counted, so they
  are lower than the project's own statistics page. Keep the definition with the column.
- **Two libraries overlap in 2022 and 2023.** During the port both repositories were active. Do
  not sum their snapshot counts.
- **People are approximate.** Distinct author names, bots removed, one author per merged pull
  request. Some contributors appear under two spellings. Keep the co-author-inclusive count
  only as an upper bound.
- **The last year is partial.** 2026 runs to 16 November.

## Registry promotion requested

Prepare a separately reviewed change in `DiogoRibeiro7/data`; this platform change makes no
upstream changes.

1. Store `growth.csv` and `yearly.csv` from the reviewed Medium-Blog commit under `raw/`,
   with their SHA-256 values and the producing script as lineage.
2. Add canonical `README.md` and schema-valid `metadata.yaml` under
   `datasets/mathlib-repository-history-2026-11-16/`.
3. Register this platform as a consumer against an exact reviewed implementation commit.
4. After merge, record the full registry commit and generate the v1 handoff with
   `--verify-local` and `--verify-checkout`.

There is currently no canonical commit, handoff hash or platform model version to fill in.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**. They use the
established [registry handoff and BlobStore/S3 path](registry-handoff-ingestion.md).

| Layer | Proposed contract |
| --- | --- |
| Bronze | Exact canonical CSVs in the content-addressed BlobStore; verify every hash before promotion; retain source commits and licence lineage. |
| Silver | `mathlib_history.snapshots`: one row per library and quarter start (library, date, commit, files, lines, theorems, definitions, deprecated, to_additive). `mathlib_history.years`: one row per year (human, bot and AI-credited commits, authors, authors with co-authors). Reject duplicate keys and negative counts. |
| Gold | Growth per year of written statements, authors per year, and the deprecation stock, as published in the article; nothing below the aggregate grain. |
| Vintage | Dataset ID, registry commit, the two upstream commits and model version; a later Mathlib release is a separate vintage, never an update in place. |

Before enabling any adapter, add bounded fixtures for the overlapping port years, a partial
final year and a renamed column, and verify exact-source replay. No publication or acceptance
result exists yet.

[registry-records]: https://github.com/DiogoRibeiro7/data/tree/source/mathlib-git-history/external
