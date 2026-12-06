# Registry ingestion to R2

The [registry ingestion workflow](../.github/workflows/registry-ingestion.yml) turns pinned registry
snapshots into typed Silver tables in the private R2 research archive, where articles find them with
`research-data search --backend r2` and pin them in `article-data.json`. No manual steps are
required for normal ingestion.

## Add a job

1. Write a [generic Silver recipe](generic-silver-curation.md) under `configs/research-ingest/`. Every
   source is an exact canonical path; JSON-stat, World Bank API and SDMX-CSV responses use the reviewed
   adapters described there.
2. Add `configs/research-ingest/<name>.job.json`:

   ```json
   {
     "schema_version": 1,
     "registry_commit": "<full 40-character commit of DiogoRibeiro7/data>",
     "recipe": "configs/research-ingest/<name>.recipe.json"
   }
   ```

   Pick a registry `main` commit that contains every source file.
3. Open a pull request. The workflow checks out the registry at that commit, builds the expected
   inventory with the registry's own `scripts/mirror_to_r2.py` (stamped with the commit date, so the
   same commit always gives the same inventory), seeds the raw cache from the checkout, curates offline
   and previews the archive identity. The run summary lists every table with its row count and Parquet
   SHA-256. No secret is available to pull requests.
4. Merge. On `main` the same steps run, then `archive-generic --backend r2 --apply` publishes the
   Parquet files and, last, the complete catalogue, and a search confirms the tables are discoverable.
   Matching objects are reused, so a rerun publishes nothing new. Manual runs can select one job and
   can skip publication.

The curation evidence (inputs, curation manifest, archive plan and result) is kept as a workflow
artifact for 90 days. The registry, the recipe and the job file remain the durable record.

## Credentials

The publication step uses the same repository secrets as the registry's R2 workflows
(`r2-mirror.yml` and `r2-restricted-backup.yml` in [DiogoRibeiro7/data](https://github.com/DiogoRibeiro7/data)):
`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` and `R2_BUCKET`, with `R2_ENDPOINT` optional
(default `https://<R2_ACCOUNT_ID>.r2.cloudflarestorage.com`). They are mapped to the platform's
`DPL_S3_BUCKET`, `DPL_S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` only in that
step, which runs only on `main` and manual runs. A missing secret fails the run with its name, never
its value. The archive is written under the `research/curated` prefix of that bucket.

## Jobs

| Job | Registry commit | Tables |
| --- | --- | --- |
| [portugal-gdp-population-revision](../configs/research-ingest/portugal-gdp-population-revision.job.json) | `88f2ad2` | 13 tables in `pt-gdp-population-revision`: eight Eurostat tables, the World Bank WDI panel, OECD employment by place of birth, declared remuneration per job, anchors and rebenchmarking episodes |
| [tennessee-project-star](../configs/research-ingest/tennessee-project-star.job.json) | `9cfd276` | 1 table, `tennessee-project-star.students`: the Project STAR student-level public-access file (AER), 11,598 children and 48 columns, one row per child |
