# U.S. House votes, seats and map drawers: platform proposal

Status: **canonical sources registered; platform ingestion not enabled**.
This proposal defines the intended platform contract for a state-by-election panel of U.S. House
votes, seats and who controlled each congressional map, 1972-2026. It does not enable ingestion,
curation, PostgreSQL publication or serving.

The registry holds the two hand-built inputs as canonical datasets, added on branch
`data/us-house-votes-seats-2026` of `DiogoRibeiro7/data` at commit
`4db3630ffc3c30b8aca7bd72fc79a2cd16f84aff` (record the merge commit here once it exists), and pins
the three upstream election files as external references at the same commit:

| Registry ID | Layer | Contents |
| --- | --- | --- |
| `us-house-2026-statewide-results` | canonical, CC BY 4.0 | statewide House vote and seats, 37 states, final count of 15 December 2026; national vote; unofficial count of 17 November 2026 |
| `us-house-map-drawers-1972-2026` | canonical, CC BY 4.0 | 165 congressional plans in 33 states, who controlled the drawing, confidence |
| `medsl-us-house-1976-2022` | external | MEDSL candidate-level House returns, TidyTuesday mirror pinned by commit |
| `judgeit-house6311` | external | ICPSR 6311 district shares as packaged in JudgeIt 1.5.1, used for 1972 and 1974 |
| `medsl-2024-precinct-returns` | external | MEDSL 2024 precinct returns, 51 state files pinned by commit |

## Why keep it

Every two years the House produces a new cross-section, and the 2025-2026 round showed that maps now
change in the middle of a decade. The first consumer, `Medium-Blog/house-votes-seats-gerrymandering`,
rebuilds 11,745 district results from the three external sources at every run and reproduces the
official party division of the House at all 27 elections from 1972 to 2024. A curated district table
and a state-election panel would let later work reuse that cleaning instead of repeating it, and the
2026 district file, once MEDSL publishes it, would slot in as one more vintage.

## Source characteristics the platform must preserve rather than repair

- 2026 enters as statewide totals only; never impute district results from them.
- Louisiana's 2026 votes are the 3 November open primary, while its seats include the 12 December runoffs.
- Uncontested districts carry no votes for the losing party; keep the raw share and the imputed share
  (75/25 convention) as separate columns.
- `drawer` codes are judgements with a `confidence` column; version any recoding as a new snapshot.
- The external sources are consumer-fetched and checksum-verified; redistribution of the JudgeIt and
  MEDSL 2024 bytes is unresolved, so the Bronze layer may cache them only privately.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**. They use the
established [registry handoff and BlobStore/S3 path](registry-handoff-ingestion.md).

| Layer | Proposed contract |
| --- | --- |
| Bronze | Exact pinned files with their hashes; canonical files from the registry commit, external files from their upstream commits. |
| Silver | One row per year, state and district, 1972-2024: votes by party, winner, contested flag, source. Reject duplicate districts and any year whose winners do not sum to the official party division. |
| Gold | One row per year and state, 1972-2026: seats, two-party vote raw and imputed, uniform-swing bias, map drawer and plan identifier. |
| Vintage | Registry commit and file hashes per input; the 2026 statewide snapshot date. |

The aggregation the Silver layer must reproduce is `build_returns.py` in the Medium-Blog companion; the
Gold layer is `state_panel.py`. Before enabling any adapter, add bounded fixtures for fusion candidates,
a Louisiana runoff, a court-ordered special election and a district with no major-party opponent. No
publication or acceptance result exists yet.
