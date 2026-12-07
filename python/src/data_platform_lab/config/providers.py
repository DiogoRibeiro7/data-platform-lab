"""Provider registry: capabilities kept apart from suppliers, and free-tier quotas.

A *capability* is what the platform needs (object storage, relational SQL, columnar
analytics, vector search, ...). A *provider* is one supplier's service and plan that may
offer it. Every claim carries its evidence:

* ``documented`` - the supplier's documentation says so; nothing has been run;
* ``verified`` - a live probe in this repository exercised it (see the provider's docs page);
* ``unsupported`` - documented as unavailable on this plan, so callers must fail explicitly;
* ``unknown`` - neither documented nor tested.

Each provider also records its *deployment status* (``operational``: live probes passed
against the hosted service; ``unverified``: implemented, not yet verified live;
``inactive``: prepared or documented only and never contacted; ``local``: no hosted
resources), its category and engine, how it authenticates, and the *names* of the settings
that hold its credentials or identities (never values).

Quotas are the documented free-tier limits. Consumption is supplied separately with its
basis: ``measured`` (the provider's figure for the whole quota scope), ``lower-bound`` (a
measured part, such as one branch of a project) or ``estimated``. A quota without a figure is
reported as ``unknown``, never as zero use. Where the documentation gives "GB" without saying
decimal or binary, the smaller decimal value is recorded so thresholds trigger early.

Threshold policy for a measured ratio ``used / limit``:

* ``>= 0.70`` - ``info``: report it;
* ``>= 0.85`` - ``restrict-large``: refuse large or optional publications;
* ``>= 0.95`` - ``stop-non-essential``: refuse every non-essential publication.

A large publication also needs every relevant quota *measured* below 0.85; unknown,
lower-bound and estimated figures do not establish capacity (see :func:`gate`).

The provider-independent model moved to :mod:`data_platform_core.config.providers` (ADR 0004):
the size constants and ratio thresholds, :class:`Capability`, :class:`Evidence`,
:class:`ProviderStatus`, :class:`Action`, :class:`Quota`, :class:`Provider`,
:class:`UnsupportedCapabilityError`, :class:`Basis`, :class:`Measurement`, :class:`Assessment` and
:func:`gate`. They are re-exported here; import them from there. The re-export is removed no
earlier than Phase 9 (``docs/architecture/deprecations.md``). This module keeps the registry: the
documentation URLs, :data:`PROVIDERS`, :func:`provider`, :func:`providers_for` and :func:`assess`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from data_platform_core.config.providers import GB as GB
from data_platform_core.config.providers import GIB as GIB
from data_platform_core.config.providers import INFO_RATIO as INFO_RATIO
from data_platform_core.config.providers import RESTRICT_RATIO as RESTRICT_RATIO
from data_platform_core.config.providers import STOP_RATIO as STOP_RATIO
from data_platform_core.config.providers import Action as Action
from data_platform_core.config.providers import Assessment as Assessment
from data_platform_core.config.providers import Basis as Basis
from data_platform_core.config.providers import Capability as Capability
from data_platform_core.config.providers import Evidence as Evidence
from data_platform_core.config.providers import Measurement as Measurement
from data_platform_core.config.providers import Provider as Provider
from data_platform_core.config.providers import ProviderStatus as ProviderStatus
from data_platform_core.config.providers import Quota as Quota
from data_platform_core.config.providers import (
    UnsupportedCapabilityError as UnsupportedCapabilityError,
)
from data_platform_core.config.providers import gate as gate

_R2_PRICING = "https://developers.cloudflare.com/r2/pricing/"
_NEON_PLANS = "https://neon.com/docs/introduction/plans"
_TIDB_LIMITS = "https://docs.pingcap.com/tidbcloud/serverless-limitations/"
_TIDB_PRICING = "https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/"
_ATLAS_FREE = "https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/"
_ATLAS_SEARCH = "https://www.mongodb.com/docs/atlas/atlas-search/limitations/"
_MOTHERDUCK_PRICING = "https://motherduck.com/pricing/"
_MOTHERDUCK_BILLING = "https://motherduck.com/docs/about-motherduck/billing/pricing/"
_BIGQUERY_SANDBOX = "https://docs.cloud.google.com/bigquery/docs/sandbox"
_FIRESTORE_PRICING = "https://firebase.google.com/docs/firestore/pricing"
_GCP_AUTH = (
    "Application Default Credentials: gcloud user login locally; Workload Identity "
    "Federation (short-lived, no keys) in GitHub Actions"
)
_GCP_IDENTITIES = ("GCP_WORKLOAD_IDENTITY_PROVIDER", "GCP_SERVICE_ACCOUNT")
_GCP_GUARD = (
    "No billing account. Every hosted command reads the project's billing state and stops if "
    "billing is found enabled while GCP_ALLOW_BILLING=false (an application policy, not a "
    "Google Cloud spending limit); unknown billing state blocks writes."
)

PROVIDERS: Mapping[str, Provider] = {
    "cloudflare-r2": Provider(
        provider_id="cloudflare-r2",
        supplier="Cloudflare",
        service="R2 object storage (S3-compatible API)",
        plan="Free tier (Standard storage)",
        env_file=".env.r2",
        capabilities={Capability.OBJECT_STORAGE: Evidence.VERIFIED},
        quotas=(
            Quota(
                "storage",
                10 * GB,
                "bytes",
                "month-average",
                "account",
                _R2_PRICING,
                "10 GB-month of Standard storage.",
            ),
            Quota(
                "class-a-operations",
                1_000_000,
                "operations",
                "month",
                "account",
                _R2_PRICING,
                "Writes, lists and other mutating operations.",
            ),
            Quota(
                "class-b-operations",
                10_000_000,
                "operations",
                "month",
                "account",
                _R2_PRICING,
                "Reads (GET/HEAD).",
            ),
        ),
        spending_guard="Usage beyond the free tier is billed; there is no automatic cap.",
        docs="docs/cloudflare-r2.md",
        category="object-storage",
        engine="r2",
        auth="Bucket-scoped S3 access keys, one pair per role",
        credential_references=(
            "DPL_CURATED_ACCESS_KEY_ID",
            "DPL_CURATED_SECRET_ACCESS_KEY",
            "DPL_CURATED_READ_ACCESS_KEY_ID",
            "DPL_CURATED_READ_SECRET_ACCESS_KEY",
            "DPL_MIRROR_ACCESS_KEY_ID",
            "DPL_MIRROR_SECRET_ACCESS_KEY",
        ),
    ),
    "neon": Provider(
        provider_id="neon",
        supplier="Neon",
        service="Serverless PostgreSQL",
        plan="Free",
        env_file=".env.neon",
        capabilities={
            Capability.RELATIONAL_SQL: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.DOCUMENTED,
            Capability.FULL_TEXT_SEARCH: Evidence.DOCUMENTED,
        },
        quotas=(
            Quota(
                "storage",
                1 * GB,
                "bytes",
                "instant",
                "project",
                _NEON_PLANS,
                "Writes fail when the project exceeds its storage allowance.",
            ),
            Quota(
                "compute",
                100,
                "cu-hours",
                "month",
                "project",
                _NEON_PLANS,
                "Compute is suspended (SQLSTATE 53000) when exhausted.",
            ),
            Quota("network-transfer", 5 * GB, "bytes", "month", "project", _NEON_PLANS),
            Quota("branches", 10, "branches", "instant", "project", _NEON_PLANS),
        ),
        spending_guard="The Free plan has no billing; limits suspend compute or block writes.",
        docs="docs/neon-integration.md",
        category="relational",
        engine="postgresql",
        auth="Connection string with a database role password",
        credential_references=("DATABASE_URL", "DATABASE_URL_UNPOOLED"),
    ),
    "tidb-starter": Provider(
        provider_id="tidb-starter",
        supplier="PingCAP",
        service="TiDB Cloud Starter (MySQL-compatible, distributed)",
        plan="Starter with a $0 monthly spending limit",
        env_file=".env.tidb",
        # Verified by `data-platform-lab tidb capabilities --writer --tiflash` against the
        # eu-central-1 Starter instance on 2026-12-06 (TiDB v8.5.3); see docs/tidb.md.
        capabilities={
            Capability.RELATIONAL_SQL: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.VERIFIED,
            Capability.DISTRIBUTED_TRANSACTIONS: Evidence.DOCUMENTED,
            Capability.COLUMNAR_ANALYTICS: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.VERIFIED,
            Capability.VECTOR_STORAGE: Evidence.VERIFIED,
            Capability.VECTOR_SIMILARITY: Evidence.VERIFIED,
            Capability.VECTOR_INDEX: Evidence.VERIFIED,
            Capability.FULL_TEXT_SEARCH: Evidence.VERIFIED,
        },
        quotas=(
            Quota(
                "row-storage",
                5 * GIB,
                "bytes",
                "instant",
                "instance",
                _TIDB_PRICING,
                "Free allowance for each of the first five instances.",
            ),
            Quota(
                "columnar-storage",
                5 * GIB,
                "bytes",
                "instant",
                "instance",
                _TIDB_PRICING,
                "TiFlash replicas; Starter keeps two replicas of each table.",
            ),
            Quota(
                "request-units",
                50_000_000,
                "request-units",
                "month",
                "instance",
                _TIDB_PRICING,
                "New connections are refused when exhausted at $0.",
            ),
            Quota("connections", 400, "connections", "instant", "instance", _TIDB_LIMITS),
        ),
        spending_guard="Keep the monthly spending limit at $0 (console, manual check).",
        docs="docs/tidb.md",
        category="relational",
        engine="tidb",
        auth="Separate reader and writer database users over verified TLS",
        credential_references=(
            "TIDB_READER_USER",
            "TIDB_READER_PASSWORD",
            "TIDB_WRITER_USER",
            "TIDB_WRITER_PASSWORD",
        ),
    ),
    "mongodb-atlas": Provider(
        provider_id="mongodb-atlas",
        supplier="MongoDB",
        service="MongoDB Atlas document database (cluster dpl-mongodb)",
        plan="Free (M0)",
        env_file=".env.mongodb",
        # Verified by `data-platform-lab mongodb capabilities --search` against dpl-mongodb
        # (M0, MongoDB 8.0) on 2026-12-06; probe collections and search indexes were dropped
        # afterwards. See docs/mongodb-atlas.md.
        capabilities={
            Capability.DOCUMENT_STORE: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.VERIFIED,
            Capability.CHANGE_STREAMS: Evidence.VERIFIED,
            Capability.FULL_TEXT_SEARCH: Evidence.VERIFIED,
            Capability.VECTOR_STORAGE: Evidence.VERIFIED,
            Capability.VECTOR_SIMILARITY: Evidence.VERIFIED,
            Capability.VECTOR_INDEX: Evidence.VERIFIED,
            Capability.RELATIONAL_SQL: Evidence.UNSUPPORTED,
        },
        quotas=(
            Quota(
                "storage",
                0.5 * GB,
                "bytes",
                "instant",
                "cluster",
                _ATLAS_FREE,
                "Documented as 0.5 GB; writes are refused once it is exceeded.",
            ),
            Quota("connections", 500, "connections", "instant", "cluster", _ATLAS_FREE),
            Quota(
                "operations-per-second",
                100,
                "operations",
                "second",
                "cluster",
                _ATLAS_FREE,
                "Operations beyond the rate are throttled.",
            ),
            Quota("data-transfer-in", 10 * GB, "bytes", "rolling-7-days", "cluster", _ATLAS_FREE),
            Quota("data-transfer-out", 10 * GB, "bytes", "rolling-7-days", "cluster", _ATLAS_FREE),
            Quota("databases", 100, "databases", "instant", "cluster", _ATLAS_FREE),
            Quota("collections", 500, "collections", "instant", "cluster", _ATLAS_FREE),
            Quota(
                "search-indexes",
                3,
                "indexes",
                "instant",
                "cluster",
                _ATLAS_SEARCH,
                "Atlas Search and Vector Search indexes combined.",
            ),
        ),
        spending_guard=(
            "M0 is free and has no billing; never upgrade the tier or enable paid backup or "
            "search nodes (console, manual check)."
        ),
        docs="docs/mongodb-atlas.md",
        category="document",
        engine="mongodb",
        status=ProviderStatus.OPERATIONAL,
        auth="One database user; Atlas Administration API service account for tier checks",
        credential_references=(
            "MONGODB_USERNAME",
            "MONGODB_PASSWORD",
            "MONGODB_ATLAS_CLIENT_ID",
            "MONGODB_ATLAS_CLIENT_SECRET",
        ),
    ),
    "motherduck": Provider(
        provider_id="motherduck",
        supplier="MotherDuck",
        service="MotherDuck serverless DuckDB (database data_platform_lab)",
        plan="Lite (md_user_info() org_type 'free', checked on every hosted write)",
        env_file=".env.motherduck",
        # Verified by `data-platform-lab motherduck capabilities` against data_platform_lab on
        # 2026-12-06 (DuckDB v2.0.1, extension v2.0.1-2026-12-84); see docs/motherduck.md.
        # Iceberg and DuckLake are documented by MotherDuck but deliberately not exercised:
        # both would need a new catalogue or R2 credentials stored in MotherDuck.
        capabilities={
            Capability.RELATIONAL_SQL: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.VERIFIED,
            Capability.COLUMNAR_ANALYTICS: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.VERIFIED,
            Capability.VECTOR_STORAGE: Evidence.VERIFIED,
            Capability.VECTOR_SIMILARITY: Evidence.VERIFIED,
            Capability.HYBRID_EXECUTION: Evidence.VERIFIED,
            Capability.ICEBERG_TABLES: Evidence.DOCUMENTED,
            Capability.DUCKLAKE_TABLES: Evidence.DOCUMENTED,
            Capability.DOCUMENT_STORE: Evidence.UNSUPPORTED,
        },
        quotas=(
            Quota(
                "storage",
                10 * GB,
                "bytes",
                "month-average",
                "organization",
                _MOTHERDUCK_PRICING,
                "10 GB included on Lite.",
            ),
            Quota(
                "compute",
                10,
                "cu-hours",
                "month",
                "organization",
                _MOTHERDUCK_BILLING,
                "10 Compute Unit hours of Pulse per month.",
            ),
            Quota("users", 3, "users", "instant", "organization", _MOTHERDUCK_BILLING),
            Quota(
                "service-accounts", 2, "accounts", "instant", "organization", _MOTHERDUCK_BILLING
            ),
        ),
        spending_guard=(
            "No payment method; never upgrade (console, manual check). Hosted writes require "
            "plan Lite. Without a card MotherDuck does not invoice Lite and throttles to a daily "
            "CPU budget instead, but its pricing page still says overage is billed, so the quota "
            "gate stops publications early. Internal use only: no public-facing dashboards."
        ),
        docs="docs/motherduck.md",
        category="analytical",
        engine="duckdb",
        auth="Access token passed only in the DuckDB connection configuration",
        credential_references=("MOTHERDUCK_TOKEN",),
    ),
    "mongodb": Provider(
        provider_id="mongodb",
        supplier="MongoDB",
        service="Local disposable MongoDB (Docker Compose serving sink)",
        plan="Self-hosted on the developer machine or CI runner",
        env_file=None,
        capabilities={Capability.DOCUMENT_STORE: Evidence.DOCUMENTED},
        quotas=(),
        spending_guard="Runs locally; no hosted resources.",
        docs="docs/ons-pay-portable-publishing.md",
        category="document",
        engine="mongodb",
        status=ProviderStatus.LOCAL,
        auth="Loopback connection to a disposable local server",
    ),
    "bigquery": Provider(
        provider_id="bigquery",
        supplier="Google Cloud",
        service="BigQuery dataset data_platform_lab (location EU)",
        plan="BigQuery Sandbox (no billing account; billing state read on every hosted command)",
        env_file=".env.gcp",
        # Verified by `data-platform-lab gcp capabilities` against data_platform_lab (EU) on
        # 2026-12-06 through local ADC; nothing is stored by the probes. Full-text search is
        # the SEARCH function (no search index). The Sandbox refuses DML, so multi-statement
        # transactions are unsupported; BigLake Iceberg tables need billing.
        capabilities={
            Capability.RELATIONAL_SQL: Evidence.VERIFIED,
            Capability.COLUMNAR_ANALYTICS: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.VERIFIED,
            Capability.FULL_TEXT_SEARCH: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.UNSUPPORTED,
            Capability.ICEBERG_TABLES: Evidence.UNSUPPORTED,
            Capability.DOCUMENT_STORE: Evidence.UNSUPPORTED,
        },
        quotas=(
            Quota(
                "storage-lifetime",
                10 * GIB,
                "bytes",
                "lifetime",
                "project",
                _BIGQUERY_SANDBOX,
                "A lifetime Sandbox allowance: deleting or expiring data does not refund it.",
            ),
            Quota(
                "query-bytes",
                1 << 40,
                "bytes",
                "month",
                "project",
                _BIGQUERY_SANDBOX,
                "1 TiB of processed query data per month; at least 10 MiB per table per query.",
            ),
        ),
        spending_guard=_GCP_GUARD
        + " Every query is dry-run first and capped by BIGQUERY_MAX_BYTES_BILLED; tables "
        "expire after 60 days, so the Sandbox is never the durable copy (R2 is).",
        docs="docs/google-cloud.md",
        category="analytical",
        engine="bigquery",
        auth=_GCP_AUTH,
        credential_references=_GCP_IDENTITIES,
    ),
    "firestore": Provider(
        provider_id="firestore",
        supplier="Google Cloud",
        service="Firestore Native database (default) (location eur3, Standard edition)",
        plan="Free quota, Standard edition (no billing account)",
        env_file=".env.gcp",
        # Verified by `data-platform-lab gcp capabilities --write-probes` against (default)
        # on 2026-12-06 through local ADC. Real-time listeners are documented but never opened.
        capabilities={
            Capability.DOCUMENT_STORE: Evidence.VERIFIED,
            Capability.JSON_DOCUMENTS: Evidence.VERIFIED,
            Capability.TRANSACTIONS: Evidence.VERIFIED,
            Capability.CHANGE_STREAMS: Evidence.DOCUMENTED,
            Capability.RELATIONAL_SQL: Evidence.UNSUPPORTED,
            Capability.FULL_TEXT_SEARCH: Evidence.UNSUPPORTED,
        },
        quotas=(
            Quota(
                "storage",
                1 * GIB,
                "bytes",
                "instant",
                "database",
                _FIRESTORE_PRICING,
                "Documents plus index entries.",
            ),
            Quota(
                "document-reads",
                50_000,
                "operations",
                "day-pacific",
                "project",
                _FIRESTORE_PRICING,
                "Resets at midnight Pacific time; every query costs at least one read.",
            ),
            Quota(
                "document-writes",
                20_000,
                "operations",
                "day-pacific",
                "project",
                _FIRESTORE_PRICING,
                "Resets at midnight Pacific time.",
            ),
            Quota(
                "document-deletes",
                20_000,
                "operations",
                "day-pacific",
                "project",
                _FIRESTORE_PRICING,
                "Resets at midnight Pacific time.",
            ),
            Quota("outbound-transfer", 10 * GIB, "bytes", "month", "project", _FIRESTORE_PRICING),
        ),
        spending_guard=_GCP_GUARD
        + " Only the (default) database qualifies for the free quota; no backups, "
        "point-in-time recovery or TTL policies.",
        docs="docs/google-cloud.md",
        category="document",
        engine="firestore",
        auth=_GCP_AUTH,
        credential_references=_GCP_IDENTITIES,
    ),
    "gcs": Provider(
        provider_id="gcs",
        supplier="Google Cloud",
        service="Cloud Storage (no bucket)",
        plan="Not provisioned: buckets require billing",
        env_file=".env.gcp",
        capabilities={Capability.OBJECT_STORAGE: Evidence.DOCUMENTED},
        quotas=(),
        spending_guard="Inactive. GCS_BUCKET stays empty until the owner authorises a bucket.",
        docs="docs/google-cloud.md",
        category="object-storage",
        engine="gcs",
        status=ProviderStatus.INACTIVE,
        auth=_GCP_AUTH,
    ),
    "biglake": Provider(
        provider_id="biglake",
        supplier="Google Cloud",
        service="BigLake Iceberg REST catalogue (not provisioned)",
        plan="Not provisioned: the BigLake API requires billing",
        env_file=".env.gcp",
        capabilities={Capability.ICEBERG_TABLES: Evidence.DOCUMENTED},
        quotas=(),
        spending_guard="Inactive. The local PostgreSQL Iceberg catalogue remains in use.",
        docs="docs/google-cloud.md",
        category="lakehouse-catalogue",
        engine="iceberg-rest",
        status=ProviderStatus.INACTIVE,
        auth=_GCP_AUTH,
    ),
    "pubsub": Provider(
        provider_id="pubsub",
        supplier="Google Cloud",
        service="Pub/Sub (no topics or subscriptions)",
        plan="Not provisioned: Pub/Sub requires billing",
        env_file=".env.gcp",
        capabilities={Capability.EVENT_BROKER: Evidence.DOCUMENTED},
        quotas=(),
        spending_guard="Inactive. Kafka remains the event broker.",
        docs="docs/google-cloud.md",
        category="event-broker",
        engine="pubsub",
        status=ProviderStatus.INACTIVE,
        auth=_GCP_AUTH,
    ),
}


def provider(provider_id: str) -> Provider:
    """Return a registered provider or fail with the known identifiers."""
    try:
        return PROVIDERS[provider_id]
    except KeyError:
        known = ", ".join(sorted(PROVIDERS))
        raise KeyError(f"Unknown provider {provider_id!r}; known: {known}.") from None


def providers_for(capability: Capability) -> list[tuple[str, Evidence]]:
    """List active providers offering a capability, best evidence first (inactive excluded)."""
    order = {Evidence.VERIFIED: 0, Evidence.DOCUMENTED: 1}
    offered = [
        (item.provider_id, item.evidence(capability))
        for item in PROVIDERS.values()
        if item.evidence(capability) in order and item.status is not ProviderStatus.INACTIVE
    ]
    return sorted(offered, key=lambda pair: (order[pair[1]], pair[0]))


def assess(measurements: Iterable[Measurement]) -> list[Assessment]:
    """Assess every documented quota; quotas without a measurement stay ``unknown``."""
    indexed: dict[tuple[str, str], Measurement] = {}
    for item in measurements:
        if item.provider_id not in PROVIDERS:
            raise KeyError(f"Unknown provider {item.provider_id!r} in measurements.")
        quotas = {quota.metric: quota for quota in PROVIDERS[item.provider_id].quotas}
        quota = quotas.get(item.metric)
        if quota is None:
            raise KeyError(f"{item.provider_id} has no quota named {item.metric!r}.")
        if item.unit != quota.unit:
            raise ValueError(f"{item.provider_id} {item.metric} must be measured in {quota.unit}.")
        if item.value is not None and item.value < 0:
            raise ValueError(f"{item.provider_id} {item.metric} cannot be negative.")
        key = (item.provider_id, item.metric)
        if key in indexed:
            raise ValueError(f"Duplicate measurement for {item.provider_id} {item.metric}.")
        indexed[key] = item
    return [
        Assessment(item.provider_id, quota, indexed.get((item.provider_id, quota.metric)))
        for item in PROVIDERS.values()
        for quota in item.quotas
    ]
