# EU government finance panel: canonical source proposal

Status: **blocked on a trusted handoff**. Both inputs are canonical datasets in the data
registry, so no rights or snapshot question remains open. This proposal defines the intended
consumer contract for a country-year panel of general government revenue, expenditure,
investment, depreciation, interest, capital transfers and subsector balances for the EU27 since
1995. It does not enable ingestion, curation, PostgreSQL publication or serving.

## Why keep it

The series *Public Investment, Debt and the Rules* (seven Medium articles planned from the session
of 1 December 2026) keeps returning to the same budget accounts: what consolidations cut, how much
net investment there is, how a fiscal rule would judge a budget, and how much of a headline balance
comes from social security funds. Part 1 (`Medium-Blog/golden-rule-fixed-baseline`) is the first
consumer; Part 3 (the Social Security surplus) and Part 7 (spending categories as demand) will need
the same panel, with more items. A single curated panel avoids each article rebuilding it from
JSON-stat.

## Proposed source

| Property | Selected value |
| --- | --- |
| Registry datasets | `eurostat-government-spending-gdp-2026-11-28` (commit `09351da3`) and `eurostat-government-capital-subsectors-2026-12-01` (branch `consumer/medium-blog-golden-rule-fixed-baseline`, commit `9170420d`; record the merge commit here once it exists) |
| Release | gov_10a_main of 21 October 2026 for every fiscal item; nama_10_gdp of 27 November 2026 for GDP |
| Countries and years | EU27 at fixed membership, 1995-2025 (837 country-years) |
| S13 items, % of GDP | TE, TR, B9, B1G, P3, P2, D1PAY, D62PAY, D632PAY, P51G, P51C, D41PAY, D9PAY, D9REC |
| Subsectors, % of GDP | B9 for S1311, S1312 (federal countries only), S1313, S1314 |
| GDP | B1GQ in EUR millions (CP_MEUR) and real growth (CLV_PCH_PRE) |

Source characteristics the platform must preserve rather than repair:

- Every value is a percentage of GDP rounded to one decimal, so identities such as B9 = TR - TE hold
  only within rounding (up to 0.2 points of GDP once converted to euros and compared across years).
  Keep the published values; do not rebalance them.
- S1312 cells are flagged missing (`m`) in the 24 unitary states; that is a structural absence, not
  missing data.
- Subsector balances are not consolidated with each other and do not sum to the S13 balance.
- Denmark's total revenue and balance for 2024-2025 are absent from this release.
- Provisional (`p`) and break (`b`) flags come with the values and must travel with them.

## Intended contract

A silver table keyed by `geo` and `year` with one column per item, the flag of each value, and the
release date of the source dataset; a gold view adding net investment (P51G - P51C), net capital
transfers (D9PAY - D9REC) and nominal growth. Consumers pin the registry commit, not the live
Eurostat API.

## Handoff requested

1. Merge the registry branch and record the merge commit above.
2. Hand off both datasets to the platform at that commit; ingest the raw JSON-stat without
   modification and build the silver table with the flags.
3. Register the platform as a consumer of both datasets.
