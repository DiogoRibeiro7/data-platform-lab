# ALFRED vintage acquisition

The platform can acquire a single historical FRED observation window, or reuse
an exact verified request already stored by the
[offline importer](alfred-offline-import.md). The response and credential-free
request parameters use the same content-addressed envelope as the importer.
This is a provider-neutral research input: series selection, forecast origins
and feature construction remain consumer responsibilities.

From the platform Python directory, after installing the existing dependencies:

```powershell
poetry run python -m data_platform_lab.ingestion.alfred_acquire --series SERIES_ID --as-of YYYY-MM-DD --start YYYY-MM-DD --end YYYY-MM-DD --root ../data/object-store --cache-only
```

Replace the placeholders with a registered series and historical dates. This
offline command reports the verified object key or fails on a cache miss;
it needs no credentials. For an explicit live acquisition, configure
`FRED_API_KEY` in the local environment using your existing secret-management
procedure, remove `--cache-only`, and clear the variable when finished.
Never place the key in command arguments, configuration committed to Git,
receipts or shared logs. See the [FRED API key documentation](https://fred.stlouisfed.org/docs/api/api_key.html).

A live cache miss makes one HTTPS request after a one-second delay, with
redirects disabled, a 30-second socket timeout and a 2 MiB response limit.
Only complete single-vintage observation responses are supported; there is
no pagination or automatic retry. The requested observation range ends no
later than the historical information date. All responses are validated
before storage and checked on readback. A corrupt object or multiple exact
request matches fails rather than silently selecting or replacing data.
The command prints only the status and immutable object key.

Use a single writer. Inputs and outputs are local and ignored by Git.
No cloud publication, dataset registration, API serving, upstream
authentication proof or redistribution approval is implied. The Python
function accepts the existing BlobStore contract for reuse in later
orchestration. Live API behavior must be checked locally; tests use synthetic
responses and never require a key or network access.

```powershell
poetry run pytest tests/test_alfred_acquire.py tests/test_alfred_import.py -v
```
