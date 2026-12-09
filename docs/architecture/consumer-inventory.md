# Consumer inventory

Repositories that read data from the registry or this platform, or that download from statistical
providers themselves, found on 2026-12-06 with GitHub code search across the owner's repositories
and a read-only scan of the candidates. No consumer code was run. Code search does not index every
file, so the list can be incomplete.

This page is public and names public repositories only. Private consumers are counted here and
listed in the private control plane.

## Consumers of the registry or the platform

| Repository | How it reads data | Pinning | Datasets | Phase 8 priority |
|---|---|---|---|---|
| `Medium-Blog` | `data_sources/*.json` contracts pointing at `raw.githubusercontent.com/DiogoRibeiro7/data/<commit>/...`; five projects resolve through `data_platform_lab` (`scripts/research_data.py`, backends `offline`, `r2`, `registry`; CI uses `registry`) | registry commit and SHA-256 per file (43 distinct commits); platform pinned to `1312d5f` | 83 contracts (62 canonical, 20 external, 1 other) | high |
| `city-wage-cost-global` | one notebook reads a registry raw URL; the others call providers directly | registry commit and SHA-256; the rest unpinned | 1 from the registry, several direct | high (partly migrated) |

Only `Medium-Blog` imports `data_platform_lab`. The registry's own `consumers/` records list 65
consumer registrations (58 from `Medium-Blog`).

Update (2026-12-09): `Medium-Blog` no longer imports `data_platform_lab`. Its
`scripts/research_data.py` imports the resolver from data-platform-access and
data-platform-lakehouse v0.3.0 (its pull request #995), and the lab's alias paths are removed
([deprecations.md](deprecations.md)).

`Medium-Blog` also has about 60 project fetchers (of about 127) that download straight from
Eurostat (32), OECD (18), World Bank (7), DBnomics (7), ECB (5), FRED (5) and INE (2), and about 50
workflows that capture provider data and commit it.

Private repositories: four read registry or curated platform data (one of them the curated
economic-dashboard bundle on R2, the only reader of `research/curated` outside this repository).

## Repositories that download directly from providers

Public, with a canonical-registry overlap worth checking first:

| Repository | Sources | Pinning | Note |
|---|---|---|---|
| `portugal-gdp-bayesian-revision` | Eurostat, World Bank, OECD | unpinned, local cache | four matching canonical datasets already exist; a monthly workflow fetches live Eurostat |
| `gdp-wage-transmission` | OECD, Eurostat | hashes recorded after each fetch | 63 dated queries |
| `portugal-minimum-wage-inflation` | Eurostat, INE, World Bank, AMECO, DGERT, GEP | hashes frozen in `config/publication_inputs.json` | 9 sources |
| `ons-mortality-counterfactual` | ONS | unpinned | a monthly workflow refreshes the forecast |

Other public repositories with provider downloads (spot-checked where hits were frequent):
`portugal-housing-generations`, `portugal-external-growth-1960-1973`,
`portugal-wage-productivity-gap`, `portugal-public-debt-interest`, `portugal-refining-resilience`,
`lisbon-spatial-dynamics`, `value-added-per-kwh`, `portugal-fiscal-balance`, `pt_gdp_regime_repo`,
`food-security-risk-lab-mysql`, `ds-projects-portfolio`, `carbon-transition-duckdb-lab` (weekly OWID
download; the registry already holds `owid-co2-data`), `short-rate-anomaly-regimes`,
`us-gdp-regime-1920`.

Private repositories: about 20 more download from Eurostat, World Bank, OECD, ECB, INE, ONS or FRED.

`blog-reproducibility` and `analytics-blog-jekyll` were checked and retrieve no data.

## Migration order (Phase 8)

Each step follows the specification's ten-point procedure: exact versions and checksums kept,
logical identity registered, retrieval replaced, the existing workflow run and its outputs
compared, offline execution checked, and no provider contacted.

1. The five `Medium-Blog` projects that already resolve through `data_platform_lab`: the access SDK
   replaces `scripts/research_data.py` with the same pins. Done on 2026-12-09: the script keeps
   its interface and imports the packages' resolver at v0.3.0, with the same pins.
2. `Medium-Blog` contracts that point at canonical registry files: the SDK resolves the same
   commit and SHA-256 from the public registry, then from the verified cache.
3. `city-wage-cost-global`, notebook 02.
4. The private curated-bundle reader, once read-only R2 credentials exist (blocker B3).
5. `portugal-gdp-bayesian-revision`, whose inputs are already canonical datasets.

Repositories that only download from providers come after their sources are registered in the
registry. Registering them is acquisition work in the registry and pipelines, and must not change
any project's methodology or silently change its data.
