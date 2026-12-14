# Lisbon historical traffic source acquisition probe

Source review dated 2026-12-14. This is a bounded, credential-free acquisition
probe for public source bytes. It is not a new raw-storage backend or a canonical
registry ingestion workflow.

## Publisher specification

The [municipal archive](https://dados.cm-lisboa.pt/dataset/monitorizacao-de-parametros-ambientais-da-cidade-de-lisboa-historico-15-07-2021-a-15-01-2024)
covers 15 July 2021 through 15 January 2024. The
[national catalog](https://dados.gov.pt/pt/datasets/monitorizacao-de-parametros-ambientais-da-cidade-de-lisboa-historico-15-07-2021-a-15-01-2024/)
identifies the licence as CC BY 4.0, with Município de Lisboa as publisher.
Retain attribution and the license reference in any downstream registration.

The [municipal metadata PDF](https://dados.cm-lisboa.pt/dataset/9954113c-3f2c-44ea-a59c-5b989da83156/resource/ee75110d-8344-4ced-aa71-d500a03be834/download/daemetainformacaofinalrevisto05-04-24.pdf),
physical PDF pages 1–2 and 6, specifies:

- 80 environmental monitoring locations, not necessarily 80 traffic counters.
- Hourly vehicle counts per direction (VTH), not speed, occupancy or car-only counts.
- UTC timestamps in year/month/day/hour/minute order; local-time analysis must
  explicitly convert to Europe/Lisbon.
- Missing observations encoded as -99, distinct from genuine zero traffic.
- The publisher warns that the monitoring data are not validated.

The PDF's specification is verified, but the original CSV structure and station
coverage remain unknown until the live acquisition succeeds. The catalog resource
page reports that the CKAN datastore is inactive, so a datastore query is not
a substitute for the uploaded CSV.

## Execute

The workflow **Lisbon traffic source probe** runs automatically for changes to
the probe and can be dispatched again manually. The job summary and seven-day
artifact contain a JSON receipt. The script uses Python's standard library,
requires no tokens, and never publishes to R2 or commits source files.

Optional local equivalent, from repository root:

```bash
python python/src/data_platform_lab/ingestion/cml_traffic_probe.py \
  --report data/manifests/cml-traffic-receipt.json
```

The receipt contains actual byte lengths, SHA-256 digests, source URLs and a
bounded CSV header/shape preview. No record values, raw CSV or PDF are uploaded.
A blocked receipt records the exact acquisition or interpretation failure;
a successful workflow run means only that the diagnostic ran. An apparently
valid CSV sample does not establish a valid dataset. The byte budgets are
256 MiB for traffic and 8 MiB for metadata; exceeding a budget blocks the probe.

## Next gate

On receipt of verified source fingerprints, review the actual CSV schema, the
station/direction identity and the missing-value rules. Register approved,
immutable source objects through the existing canonical data registry and
data-platform-lab ingestion contracts. The probe does not retain source bytes,
so acquisition for canonical registration must match the recorded hashes.

Only then implement the study's common-support September 2021–2023 station panel.
Do not infer traffic changes from the nominal dates, number of monitoring
locations or a small CSV preview. No data are imputed by this step.
