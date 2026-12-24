# RCAEval RE2-OB source acquisition preflight

## Scope and status

The [merged registry source record](https://github.com/DiogoRibeiro7/data/tree/4ff32aaf1c260a22d3cbee9c7e56b839f2be7c29/external/rcaeval-microservice-telemetry)
selects the author-maintained Parquet distribution at Hugging Face revision
[8b6c06a](https://huggingface.co/datasets/phamquiluan/RCAEval/commit/8b6c06a7a15bcecdbf70b611a13b789c5925dc17).
It is an **external** source, not a canonical registry checkout. The generic
Silver recipe machinery resolves canonical paths and does not download this
upstream dataset. Avoid forcing hundreds of raw Parquet objects into Git.

This bounded acquisition tool is a source-specific lab exercise, not a new
storage implementation or a hosted deployment. It does not publish to R2,
change provider configuration, create a database, or declare an analytical
catalogue identity. Reusable ingestion and publication of reviewed files
remain behind the shared platform boundary. The first live probe, not the
offline fixtures, determines the actual schema, units and file inventory.

Cite Pham et al., WWW 2025, [arXiv:2412.17015v5](https://arxiv.org/abs/2412.17015v5),
and [data DOI](https://doi.org/10.5281/zenodo.14590730). The author's
[dataset card](https://huggingface.co/datasets/phamquiluan/RCAEval) declares MIT.

## Execute

The **RCAEval source preflight** PR workflow retrieves the pinned source
tree, verifies the case index and retrieves only one complete case to
review the actual schema. No credentials are required. The job fails
when source access, coverage, a required column, or integrity disagrees
with the reviewed contract. It uploads compact JSON receipts (not Parquet
or log/span records).

Run locally from the platform's Python directory using the committed lock:

```bash
poetry sync
WORK="$HOME/.cache/dpl/rcaeval/8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
mkdir -p "$WORK"
poetry run python -m data_platform_lab.ingestion.rcaeval_probe \
  --mode plan --work-root "$WORK/raw" --report "$WORK/plan.json"
poetry run python -m data_platform_lab.ingestion.rcaeval_probe \
  --mode probe --work-root "$WORK/raw" --report "$WORK/probe.json"
# After reviewing the inventory and the probe schema, acquire the complete subset:
poetry run python -m data_platform_lab.ingestion.rcaeval_probe \
  --mode all --work-root "$WORK/raw" --report "$WORK/acquisition.json"
```

These modes share a private staging directory outside Git and verify cached
bytes on every reuse. Plan mode downloads the case index, not case telemetry.
Probe mode downloads one complete case (for schema discovery, not model
evaluation). All mode downloads and verifies every indexed RE2-OB case and
checks the indexed row counts, source columns and injection timestamps.
A missing modality disclosed by the index is retained in the cohort.
An undeclared missing file blocks acquisition, rather than producing a
smaller, selectively successful sample. Corrupt local bytes fail closed;
remove the affected file explicitly after investigation, not automatically.

## Evidence contract

- Inspect only the publisher's fixed dataset revision; no floating "latest".
- The tree provides original object sizes and either LFS SHA-256 or Git
  blob SHA-1 (for small Git files). Verify the correct algorithm and measure
  SHA-256 of every retrieved file before renaming its staged copy.
- Validate the complete publisher-described RE2-OB factorial cohort: five
  services, six fault categories and three repeats (90 labelled cases).
- Check modality counts and compare the indexed paths with the actual tree.
  Exclude all other benchmark suites and root-cause annotation text.
- Bound case index to 4 MiB, each source object to 128 MiB, the plan/probe
  transfer to at most 128 MiB for one case and index, and the full cohort
  to 2 GiB. Abort on disagreement, including on an oversized provider object.
- Record types, row counts and timestamp/duration ranges from inspected
  files. These ranges are diagnostic evidence for selecting the correct
  units, not an automatic assertion about time semantics.
- Receipts separate the provider inventory from actually verified file
  hashes. A successful plan or one-case probe is not a verified full
  acquisition. No raw messages, span contents or credentials are printed.
- The lab staging directory is not a remotely published raw or curated
  archive; the receipt does not invent an archive fingerprint.

Case directory names encode service/fault labels. They are necessary in the
source receipt, but must be mapped to opaque IDs when preparing an analysis
view, with ground truth separated. Verify metric coverage, timestamp and
duration units, service/container mappings, trace-parent linkage and
missingness in the next curation step. The eventual service/window tables
and directed call edges should preserve the observed signals and their
provenance, without applying study-specific anomaly scores in Silver.

The ordinary unit tests use only small generated fixtures, including a
missing log modality and corrupted source/cache bytes. No external
telemetry is needed for routine tests.
