# RCAEval RE2-OB: reusable service/window preparation

The [verified source probe](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/51628795567)
confirmed a complete 90-case index, 90 log inventories, 90 trace inventories,
361 selected files and 922,515,962 source bytes at the reviewed Hugging Face
revision. It retrieved and verified one case, not the complete cohort.

The sample's metrics and log timestamps were Unix seconds. Its trace
`time` column was a clock string, not an epoch timestamp. Use the numeric
`startTime` (microseconds) and `startTimeMillis` (milliseconds) fields and
check agreement within one millisecond. The [RCAEval conversion documentation](https://github.com/phamquiluan/RCAEval/blob/main/docs/CONVERT.md)
specifies microsecond span durations and a nonzero gRPC status as an error;
these are verified against actual schemas, not inferred from the
clock-string column.

## Contract

The preparation writes six Parquet tables with opaque, deterministic case
IDs and no fault-bearing path columns. Windows are 30 seconds, relative
to the recorded injection, with half-open intervals [window, window+30).
Negative offsets belong to pre-injection windows.

| Table | Natural grain | Meaning |
| --- | --- | --- |
| cases | case | Full-record signal coverage and quality counts (audit only, not features) |
| labels | case | Injected service, fault and repeat, evaluation only |
| metric_windows | case, service, metric, window | Finite sample count, original grid row count, mean/min/max in native units |
| log_windows | case, service, window | Observed event count, nonnull messages, keyword-event count |
| span_windows | case, service, window | Completed span count, known status count, nonzero status count, mean and max duration in microseconds |
| trace_edges | case, caller, callee, window | Cross-service parent-to-child span link count |

Do not treat gaps as zero without checking the observation and service
coverage. Missing metric values are not imputed. Log keyword counts use
a fixed case-insensitive word-boundary heuristic for error, exception,
fatal, timeout, failed, failure and panic; they are not validated severity
labels. No message content, span identifier or operation text is emitted.
Keep observed service names exactly as recorded; unknown/empty names
are counted in coverage rather than mapped using the fault labels.

Span metrics use completion time (`startTime + duration`), not start time.
A parent-child edge is assigned to the later endpoint completion; neither
the child's result nor the parent's dependency is available before then.
This avoids using completed spans from the future in a diagnostic window.
Collection delays are unavailable, so completion approximates availability.
Spans are not exclusive time measures; nested spans can overlap. Exact
duplicate relevant records are collapsed and counted. Conflicting records
for one trace/span key block preparation. Unmatched non-root links are
counted, not fabricated. Same-service edges are excluded from the
cross-service graph.

Only mode=all acquisitions with all 90 cases and matching source
fingerprints are accepted. Rehash every raw input offline against its
provider identity and the measured acquisition receipt. Validate all
declared modality schemas, row counts, injection times and clock
alignment; no filtering to easier cases. The prepare step uses the full
input receipt and writes a complete batch atomically. It records output
digests, row counts, grain, code fingerprint and the source mapping in
its manifest. That mapping and the label table contain evaluation
information; never load them into the ranker or use opaque IDs as features.

## Execution

The targeted **RCAEval cohort preparation** workflow executes once on
relevant PR changes or by manual dispatch, not on unrelated CI runs or a
schedule. Full source bytes are staged in a temporary private runner
directory; only the acquisition receipt, compact tables and manifest
are uploaded. Transport failures may retry with already verified local
files; integrity/schema failures cannot retry into a passing state.

Local equivalent using the locked runtime (from the Python directory):

```bash
poetry sync --only main
WORK="$HOME/.cache/dpl/rcaeval/8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
poetry run python -m data_platform_lab.ingestion.rcaeval_probe \
  --mode all --work-root "$WORK/raw" --report "$WORK/acquisition.json"
poetry run python -m data_platform_lab.ingestion.rcaeval_prepare \
  --raw-root "$WORK/raw" --acquisition "$WORK/acquisition.json" \
  --output-dir "$WORK/prepared"
```

Preparation is offline after acquisition; it refuses to overwrite an
existing output. The compact artifacts are a reviewed curation candidate,
not an accepted hosted archive or an empirical result. Inspect the
manifest and coverage, register the verified compact snapshot under the
existing registry contract, then use generic Silver curation and the
private platform's standard archive path rather than inventing R2 pins.
No raw telemetry or provider writes are part of the PR workflow.
