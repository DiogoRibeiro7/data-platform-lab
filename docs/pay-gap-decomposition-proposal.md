# Productivity-pay gap inputs: platform proposal

Status: **ingestion configured**. The recipe `configs/research-ingest/pay-gap-decomposition.recipe.json`
curates the two canonical snapshots added to the registry on 7 December 2026 into two Silver tables under the
`pay-gap-decomposition` namespace, read at registry commit `a879ac7` (branch
`consumer/medium-blog-pay-gap-decomposition` of `DiogoRibeiro7/data`; move the job to the `main` commit whose
regenerated catalogue lists both datasets once that branch is merged). A local check of the two adapters on the
stored files produced the expected row counts (2,627 and 47,880), unique natural keys and no missing value in a
non-nullable column.

## Why keep it

The decomposition of the productivity-pay gap needs, for every country, three price indices (GDP deflator,
consumption deflator, CPI), output per worker and a median-to-mean pay ratio. AMECO (already in the registry as
`ec-ameco-autumn-2026-2026-11-27`) has the first four for about fifty economies, but no median and nothing for
China or most emerging economies. These two snapshots fill both gaps and will serve later articles on real wages,
price wedges and earnings dispersion. The first consumer is `Medium-Blog/pay-gap-decomposition`.

## Source

| Property | Selected value |
| --- | --- |
| Registry IDs | `oecd-minimum-to-mean-median-wages-2026-12-07` (one SDMX-CSV file and a manifest), `world-bank-wdi-deflators-cpi-productivity-2026-12-07` (five WDI JSON pages and a manifest), both canonical |
| OECD | `DSD_EARNINGS@MIN2AVE`, minimum wage as % of mean and of median earnings of full-time employees, 33 countries, 1960-2025 |
| World Bank | `NY.GDP.DEFL.ZS`, `NE.CON.PRVT.CN`, `NE.CON.PRVT.KN`, `FP.CPI.TOTL`, `SL.GDP.PCAP.EM.KD`, all 266 economies and aggregates, 1990-2025, release 2026-11-11 |
| Keys | OECD: the SDMX dimensions and `TIME_PERIOD`; World Bank: indicator, country, year |

Source characteristics the platform must preserve rather than repair:

- `MEAN / MEDIAN` of the two MIN2AVE percentages is the median-to-mean ratio. Israel 2000 is published as 0 for
  both; keep the zero in Silver and let consumers read it as missing.
- The MIN2AVE file has CRLF line endings, kept byte for byte in the registry by a `.gitattributes` rule.
- WDI aggregates have no ISO3 code in some rows (`countryiso3code` empty), so that column is nullable; the key
  uses the two-letter `country_id`.
- GDP deflator and constant-price bases differ by country: ratios and changes only, never cross-country levels.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**.

| Layer | Proposed contract |
| --- | --- |
| Silver | One typed table per source format, enabled by the recipe above. |
| Gold | A country × year panel of the GDP deflator, the consumption deflator (current over constant consumption), the CPI, output per worker and the median-to-mean ratio, beside the AMECO series for the same countries, with the source of each column kept. |
| Vintage | Dataset ID, registry commit, file hashes and the WDI release stamp. A new release is a new canonical dataset, never an overwrite. |
