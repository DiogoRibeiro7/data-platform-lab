# NoSQL course teaching datasets: platform proposal

Status: **pinned in the source repository, not yet a canonical registry dataset**.
This proposal records fifteen datasets that left
[`DiogoRibeiro7/nosql-databases-labs`](https://github.com/DiogoRibeiro7/nosql-databases-labs)
in December 2026 because no lab, exercise or setup script of the course used them. They are kept
here for later work (graph, text, time-series and retail examples) instead of in every student's
clone. It does not enable ingestion, curation, publication or serving.

## Where the bytes are

The files stay in the course repository's history at commit
`406a8b1078c24a5891fb5e6ef8253a2b9f481697`, the last commit of `develop` that contains them. The
[source inventory](../configs/nosql-teaching-datasets-sources.json) records, for each of the
146 files (374 MB), the path, byte count and
SHA-256, so any copy can be verified:

```bash
git clone --filter=blob:none --no-checkout https://github.com/DiogoRibeiro7/nosql-databases-labs
cd nosql-databases-labs
git checkout 406a8b1078c24a5891fb5e6ef8253a2b9f481697 -- data/foodmart
```

Single files are also reachable as
`https://raw.githubusercontent.com/DiogoRibeiro7/nosql-databases-labs/<commit>/<source_path>`,
which the [HTTPS extraction](registry-handoff-ingestion.md) can fetch once a contract pins them.

## Datasets

| Proposed ID | Source folder | Files | Size | Provenance | Licence |
| --- | --- | --- | --- | --- | --- |
| `nosql-labs-dbenvyload` | `data/DBEnvyLoad` | 6 | 49.7 MB | Unknown origin | unverified |
| `nosql-labs-graphtest` | `data/GraphTest` | 2 | 10 kB | Unknown origin | unverified |
| `nosql-labs-airbnb-data` | `data/airbnb_data` | 2 | 89 kB | Derived from Inside Airbnb listings | unverified (Inside Airbnb publishes under CC BY 4.0; check the snapshot's origin) |
| `nosql-labs-crunchbase` | `data/crunchbase` | 2 | 3.8 MB | Crunchbase sample long distributed with MongoDB courses | unverified |
| `nosql-labs-enron` | `data/enron` | 2 | 3.0 MB | Enron email corpus as released by FERC, MongoDB course copy | unverified |
| `nosql-labs-food-express` | `data/food_express` | 2 | 45 kB | Course author (synthetic) | course material |
| `nosql-labs-foodmart` | `data/foodmart` | 45 | 66.0 MB | FoodMart sample database (Pentaho/Mondrian) | unverified |
| `nosql-labs-medical-database` | `data/medical_database` | 12 | 8.2 MB | Course author (synthetic, see its README) | MIT (per its README) |
| `nosql-labs-mongomart` | `data/mongomart` | 4 | 14 kB | MongoDB University MongoMart sample | unverified |
| `nosql-labs-movies-kaggle` | `data/movies_kaggle` | 2 | 10.3 MB | Kaggle movie ratings | unverified |
| `nosql-labs-nyse` | `data/nyse` | 9 | 209.4 MB | Kaggle 'New York Stock Exchange' dataset | unverified |
| `nosql-labs-practice-data` | `data/practice_data` | 3 | 16.8 MB | Course author (generated) | course material |
| `nosql-labs-sample-databases` | `data/sample_databases` | 43 | 3.1 MB | Converted from the public sample databases; design notes by the course author | unverified for the source databases |
| `nosql-labs-wine-quality` | `data/wine_quality` | 4 | 1.7 MB | UCI Machine Learning Repository, Cortez et al. (2009) | unverified (cite Cortez et al. 2009 as winequality.names asks) |
| `nosql-labs-world-db` | `data/world-db` | 8 | 1.3 MB | MySQL World sample database (Oracle) | unverified |

"Unverified" means the course repository never recorded a licence. Settle it before a dataset
enters the canonical registry. Datasets that cannot be redistributed belong in the private
`restricted/` prefix of the registry mirror, never in a public repository.

Source characteristics the platform must preserve rather than repair:

- Six folders (`DBEnvyLoad`, `GraphTest`, `crunchbase`, `enron`, `foodmart`, `mongomart`) are `mongodump` output: each collection is a `.bson` file with a
  `.metadata.json` beside it that holds the indexes. Restore them with `mongorestore` and do not
  convert them to JSON on the way in, or types such as dates, `ObjectId` and `Decimal128` are lost.
- `nyse` holds 851,264 daily prices (4 January 2010 to 30 December 2016) as JSON Lines (`prices.jsonl`, the 98 MB
  `prices-split-adjusted.jsonl`), with `securities` and `fundamentals` and two loader scripts.
  Raw and split-adjusted prices disagree before each split by design.
- `medical_database`, `practice_data` and `food_express` are generated, not observed. Keep the
  generator script with `medical_database` so the data can be rebuilt.
- `sample_databases` also holds the course's Northwind schema-design notes (LaTeX and PDF). The
  course repository's `download_sample_databases.py` rebuilds the Northwind, Chinook, IMDB and
  Airbnb data from the public sources.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**. They use the
established [registry handoff and BlobStore/S3 path](registry-handoff-ingestion.md).

| Layer | Proposed contract |
| --- | --- |
| Registry | One canonical dataset per folder, after its licence is settled, with the inventory's SHA-256 and byte counts as the expected identities. |
| Bronze | Exact files in the content-addressed BlobStore, verified against the inventory, with the course commit as provenance. |
| Silver | Only when a consumer needs a table: `mongorestore` into a scratch MongoDB, export with types kept, then typed Parquet per collection. |
| Vintage | Dataset ID, source commit and file hashes. These datasets do not grow, so one vintage each is expected. |

## Next step

Choose which datasets are worth registering. `nyse` (time series), `enron` (text and graph) and
`foodmart` (a star schema) are the most reusable, and the generated ones can be rebuilt instead.
