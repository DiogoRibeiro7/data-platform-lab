# NoSQL course teaching datasets: platform proposal

Status: **registered in the data registry as external records, with a private copy in its R2
bucket, not as canonical datasets**.
This proposal records fifteen datasets that left
[`DiogoRibeiro7/nosql-databases-labs`](https://github.com/DiogoRibeiro7/nosql-databases-labs)
in December 2026 because no lab, exercise or setup script of the course used them. They are kept
here for later work (graph, text, time-series and retail examples) instead of in every student's
clone. It does not enable ingestion, curation, publication or serving.

## Where the bytes are

The files stay in the course repository's history at commit
`406a8b1078c24a5891fb5e6ef8253a2b9f481697`, the last commit of `develop` that contains them. The
[source inventory](../configs/nosql-teaching-datasets-sources.json) lists each of the 146 files
(374 MB) with its path, raw URL at that commit, byte count and SHA-256, in the same `files` form
as the registry's consumer contracts.

Each folder has an external record in [`DiogoRibeiro7/data`](https://github.com/DiogoRibeiro7/data)
(table below) and a request in its `private-backups/`. The registry's restricted-backup workflow
reads this inventory at a fixed commit, downloads every file, checks it against the SHA-256 and
stores it in the private R2 bucket under `restricted/sha256/<hash>`, with one manifest per record.
Fourteen of the fifteen have no recorded licence, so their bytes never enter a public repository.

To restore a folder, either from R2 (with the registry's R2 variables set) or from git:

```bash
# in a clone of DiogoRibeiro7/data
python scripts/backup_restricted_to_r2.py --restore nosql-labs-foodmart --to restored

# or from the course repository's history
git clone --filter=blob:none --no-checkout https://github.com/DiogoRibeiro7/nosql-databases-labs
cd nosql-databases-labs
git checkout 406a8b1078c24a5891fb5e6ef8253a2b9f481697 -- data/foodmart
```

## Datasets

| Registry record | Source folder | Files | Size | Provenance | Licence |
| --- | --- | --- | --- | --- | --- |
| [`nosql-labs-dbenvyload`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-dbenvyload) | `data/DBEnvyLoad` | 6 | 49.7 MB | Origin not recorded | unverified |
| [`nosql-labs-graphtest`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-graphtest) | `data/GraphTest` | 2 | 10 kB | Origin not recorded | unverified |
| [`nosql-labs-airbnb-data`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-airbnb-data) | `data/airbnb_data` | 2 | 89 kB | Synthetic (generated names such as 'Beautiful Lisbon Flat 1' and hosts 'Lisbon_Host_0'), generator not recorded | unverified (generator and author not recorded) |
| [`nosql-labs-crunchbase`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-crunchbase) | `data/crunchbase` | 2 | 3.8 MB | Crunchbase company records, apparently the sample distributed with MongoDB courses (not confirmed) | unverified |
| [`nosql-labs-enron`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-enron) | `data/enron` | 2 | 3.0 MB | Enron email corpus made public by FERC, apparently the copy distributed with MongoDB courses (not confirmed) | unverified |
| [`nosql-labs-food-express`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-food-express) | `data/food_express` | 2 | 45 kB | Synthetic, per the course data README, author and generator not recorded | unverified (author not recorded) |
| [`nosql-labs-foodmart`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-foodmart) | `data/foodmart` | 45 | 66.0 MB | FoodMart sample database (shipped with Microsoft SQL Server Analysis Services and Pentaho Mondrian), conversion not recorded | unverified |
| [`nosql-labs-medical-database`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-medical-database) | `data/medical_database` | 12 | 8.2 MB | Course author (Diogo Ribeiro), synthetic, with its generator script | MIT (its README and the course repository's LICENSE) |
| [`nosql-labs-mongomart`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-mongomart) | `data/mongomart` | 4 | 14 kB | MongoDB University MongoMart application sample (not confirmed) | unverified |
| [`nosql-labs-movies-kaggle`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-movies-kaggle) | `data/movies_kaggle` | 2 | 10.3 MB | Kaggle movie ratings, whose fields and first rows look like the MovieLens 'small' ratings (not confirmed) | unverified |
| [`nosql-labs-nyse`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-nyse) | `data/nyse` | 9 | 209.4 MB | Kaggle 'New York Stock Exchange' dataset converted to JSON Lines (file names match, not compared byte for byte) | unverified |
| [`nosql-labs-practice-data`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-practice-data) | `data/practice_data` | 3 | 16.8 MB | Generated, author and generator not recorded | unverified (author not recorded) |
| [`nosql-labs-sample-databases`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-sample-databases) | `data/sample_databases` | 43 | 3.1 MB | Converted from the public sample databases, design notes by the course author | unverified for the source databases |
| [`nosql-labs-wine-quality`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-wine-quality) | `data/wine_quality` | 4 | 1.7 MB | UCI Machine Learning Repository, Cortez et al. (2009), per winequality.names | unverified (cite Cortez et al. 2009 as winequality.names asks) |
| [`nosql-labs-world-db`](https://github.com/DiogoRibeiro7/data/tree/main/external/nosql-labs-world-db) | `data/world-db` | 8 | 1.3 MB | MySQL World sample database (Oracle), conversion script by the course | unverified |

"Unverified" means the course repository never recorded a licence. Each record's `resolution`
block says what is missing and when to reopen it. Settle the licence before a dataset becomes a
canonical registry dataset. Until then the private `restricted/` copy is the only one outside the
course repository's history.

Source characteristics the platform must preserve rather than repair:

- Six folders (`DBEnvyLoad`, `GraphTest`, `crunchbase`, `enron`, `foodmart`, `mongomart`) are `mongodump` output: each collection is a `.bson` file with a
  `.metadata.json` beside it that holds the indexes. Restore them with `mongorestore` and do not
  convert them to JSON on the way in, or types such as dates, `ObjectId` and `Decimal128` are lost.
- `nyse` holds 851,264 daily prices (4 January 2010 to 30 December 2016) as JSON Lines (`prices.jsonl`, the 98 MB
  `prices-split-adjusted.jsonl`), with `securities` and `fundamentals` and two loader scripts.
  Raw and split-adjusted prices disagree before each split by design.
- `medical_database`, `practice_data`, `food_express` and `airbnb_data` are generated, not
  observed. `airbnb_data` only borrows Inside Airbnb's column names. Only `medical_database` keeps
  its generator, so it is the one that can be rebuilt.
- `sample_databases` also holds the course's Northwind schema-design notes (LaTeX and PDF). The
  course repository's `download_sample_databases.py` rebuilds the Northwind, Chinook, IMDB and
  Airbnb data from the public sources.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**. They use the
established [registry handoff and BlobStore/S3 path](registry-handoff-ingestion.md).

| Layer | Proposed contract |
| --- | --- |
| Registry | Today: one external record per folder and a private R2 copy. Later: a canonical dataset per folder once its licence is settled, with the inventory's SHA-256 and byte counts as the expected identities. |
| Bronze | Exact files in the content-addressed BlobStore, verified against the inventory, with the course commit as provenance. |
| Silver | Only when a consumer needs a table: `mongorestore` into a scratch MongoDB, export with types kept, then typed Parquet per collection. |
| Vintage | Dataset ID, source commit and file hashes. These datasets do not grow, so one vintage each is expected. |

## Next step

When a project needs one of them, settle its licence and promote it from its external record to a
canonical dataset. `nyse` (time series), `enron` (text and graph) and `foodmart` (a star schema)
are the most reusable. `medical_database` is MIT and needs no licence work.
