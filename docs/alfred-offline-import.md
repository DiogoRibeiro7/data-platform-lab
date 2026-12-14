# Offline ALFRED import

Import existing credential-free FRED historical response envelopes into the
existing local blob store. No API key, network requests or cloud publication
are needed. The input directory contains series subdirectories with JSON
envelopes containing endpoint, query, body, sha256 (of the original UTF-8
response text), and retrieved_at (UTC).

From the platform's Python directory after installing the existing dependencies:

```powershell
poetry run python -m data_platform_lab.ingestion.alfred_import --source PATH_TO_CACHE --root ../data/object-store --expected SNAPSHOT_COUNT
poetry run pytest tests/test_alfred_import.py -v
```

All inputs are preflighted before writes. Keys are content-addressed by the
exact envelope bytes; readback is verified, and replay reuses existing objects.
The JSON summary can be redirected to an ignored local receipt file.
Use an ignored local source and destination; never commit responses or receipts.
The importer handles the single-vintage observation envelope format only.
It does not establish upstream authenticity, approve redistribution, register
datasets, perform live acquisition, or expose a serving endpoint. Those are
separate steps. A failed storage operation can leave a verified prefix; replay
reconciles it. Use a single writer. Inputs are loaded into memory, so this is
intended for bounded offline batches rather than bulk streaming.
