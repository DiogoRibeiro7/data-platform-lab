"""Provider registry: capabilities kept apart from suppliers, and free-tier quotas.

A *capability* is what the platform needs (object storage, relational SQL, columnar
analytics, vector search, ...). A *provider* is one supplier's service and plan that may
offer it. Every claim carries its evidence:

* ``documented`` - the supplier's documentation says so; nothing has been run;
* ``verified`` - a live probe in this repository exercised it (see the provider's docs page);
* ``unsupported`` - documented as unavailable on this plan, so callers must fail explicitly;
* ``unknown`` - neither documented nor tested.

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
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

GB = 1_000_000_000
GIB = 1 << 30
INFO_RATIO = 0.70
RESTRICT_RATIO = 0.85
STOP_RATIO = 0.95


class Capability(StrEnum):
    """Platform needs, independent of who supplies them."""

    OBJECT_STORAGE = "object-storage"
    RELATIONAL_SQL = "relational-sql"
    TRANSACTIONS = "transactions"
    DISTRIBUTED_TRANSACTIONS = "distributed-transactions"
    COLUMNAR_ANALYTICS = "columnar-analytics"
    JSON_DOCUMENTS = "json-documents"
    VECTOR_STORAGE = "vector-storage"
    VECTOR_SIMILARITY = "vector-similarity"
    VECTOR_INDEX = "vector-index"
    FULL_TEXT_SEARCH = "full-text-search"
    DOCUMENT_STORE = "document-store"
    CHANGE_STREAMS = "change-streams"
    HYBRID_EXECUTION = "hybrid-execution"
    ICEBERG_TABLES = "iceberg-tables"
    DUCKLAKE_TABLES = "ducklake-tables"


class Evidence(StrEnum):
    """How much is known about a provider's capability."""

    DOCUMENTED = "documented"
    VERIFIED = "verified"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class Action(StrEnum):
    """What the quota policy permits at the measured level."""

    OK = "ok"
    INFO = "info"
    RESTRICT_LARGE = "restrict-large"
    STOP_NON_ESSENTIAL = "stop-non-essential"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Quota:
    """One documented free-tier limit."""

    metric: str
    limit: float
    unit: str
    period: str
    scope: str
    source: str
    note: str = ""


@dataclass(frozen=True, slots=True)
class Provider:
    """A supplier's service and plan, with evidence-qualified capabilities."""

    provider_id: str
    supplier: str
    service: str
    plan: str
    env_file: str | None
    capabilities: Mapping[Capability, Evidence]
    quotas: tuple[Quota, ...]
    spending_guard: str
    docs: str

    def evidence(self, capability: Capability) -> Evidence:
        return self.capabilities.get(capability, Evidence.UNKNOWN)

    def require(self, capability: Capability) -> None:
        """Fail explicitly unless the capability is documented or verified."""
        evidence = self.evidence(capability)
        if evidence not in (Evidence.DOCUMENTED, Evidence.VERIFIED):
            raise UnsupportedCapabilityError(self.provider_id, capability, evidence)

    def describe(self) -> dict[str, object]:
        return {
            "provider": self.provider_id,
            "supplier": self.supplier,
            "service": self.service,
            "plan": self.plan,
            "env_file": self.env_file,
            "capabilities": {
                capability.value: self.evidence(capability).value for capability in Capability
            },
            "quotas": [
                {
                    "metric": quota.metric,
                    "limit": quota.limit,
                    "unit": quota.unit,
                    "period": quota.period,
                    "scope": quota.scope,
                    "source": quota.source,
                    **({"note": quota.note} if quota.note else {}),
                }
                for quota in self.quotas
            ],
            "spending_guard": self.spending_guard,
            "docs": self.docs,
        }


class UnsupportedCapabilityError(RuntimeError):
    """A provider was asked for a capability it does not (or is not known to) offer."""

    def __init__(self, provider: str, capability: Capability, evidence: Evidence) -> None:
        super().__init__(f"{provider} does not offer {capability.value} ({evidence.value}).")
        self.provider = provider
        self.capability = capability
        self.evidence = evidence


class Basis(StrEnum):
    """How a consumption figure was obtained."""

    MEASURED = "measured"  # the provider's own figure for the whole quota scope
    LOWER_BOUND = "lower-bound"  # a measured part of the scope; true use may be higher
    ESTIMATED = "estimated"  # derived or extrapolated, not observed


@dataclass(frozen=True, slots=True)
class Measurement:
    """Consumption of one quota metric; ``value=None`` means not measured."""

    provider_id: str
    metric: str
    value: float | None
    unit: str
    method: str
    measured_at: str | None = None
    basis: Basis = Basis.MEASURED


@dataclass(frozen=True, slots=True)
class Assessment:
    """A quota compared with its measurement under the threshold policy."""

    provider_id: str
    quota: Quota
    measurement: Measurement | None

    @property
    def ratio(self) -> float | None:
        if self.measurement is None or self.measurement.value is None:
            return None
        return self.measurement.value / self.quota.limit

    @property
    def action(self) -> Action:
        ratio = self.ratio
        if ratio is None:
            return Action.UNKNOWN
        if ratio >= STOP_RATIO:
            return Action.STOP_NON_ESSENTIAL
        if ratio >= RESTRICT_RATIO:
            return Action.RESTRICT_LARGE
        if ratio >= INFO_RATIO:
            return Action.INFO
        return Action.OK

    @property
    def confirms_capacity(self) -> bool:
        """Whether a fully measured figure shows room below the large-publication threshold."""
        measured = self.measurement is not None and self.measurement.basis is Basis.MEASURED
        return measured and self.action in (Action.OK, Action.INFO)

    def describe(self) -> dict[str, object]:
        ratio = self.ratio
        measurement = self.measurement
        return {
            "provider": self.provider_id,
            "metric": self.quota.metric,
            "limit": self.quota.limit,
            "unit": self.quota.unit,
            "period": self.quota.period,
            "used": None if measurement is None else measurement.value,
            "basis": None
            if measurement is None or measurement.value is None
            else measurement.basis.value,
            "ratio": None if ratio is None else round(ratio, 6),
            "action": self.action.value,
            "confirms_capacity": self.confirms_capacity,
            "method": None if measurement is None else measurement.method,
            "measured_at": None if measurement is None else measurement.measured_at,
            "source": self.quota.source,
        }


_R2_PRICING = "https://developers.cloudflare.com/r2/pricing/"
_NEON_PLANS = "https://neon.com/docs/introduction/plans"
_TIDB_LIMITS = "https://docs.pingcap.com/tidbcloud/serverless-limitations/"
_TIDB_PRICING = "https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/"
_ATLAS_FREE = "https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/"
_ATLAS_SEARCH = "https://www.mongodb.com/docs/atlas/atlas-search/limitations/"
_MOTHERDUCK_PRICING = "https://motherduck.com/pricing/"
_MOTHERDUCK_BILLING = "https://motherduck.com/docs/about-motherduck/billing/pricing/"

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
    ),
    "mongodb-atlas": Provider(
        provider_id="mongodb-atlas",
        supplier="MongoDB",
        service="MongoDB Atlas document database (cluster dpl-mongodb)",
        plan="Free (M0)",
        env_file=".env.mongodb",
        # Documented only until `data-platform-lab mongodb capabilities` passes against the
        # hosted cluster; see docs/mongodb-atlas.md.
        capabilities={
            Capability.DOCUMENT_STORE: Evidence.DOCUMENTED,
            Capability.JSON_DOCUMENTS: Evidence.DOCUMENTED,
            Capability.TRANSACTIONS: Evidence.DOCUMENTED,
            Capability.CHANGE_STREAMS: Evidence.DOCUMENTED,
            Capability.FULL_TEXT_SEARCH: Evidence.DOCUMENTED,
            Capability.VECTOR_STORAGE: Evidence.DOCUMENTED,
            Capability.VECTOR_SIMILARITY: Evidence.DOCUMENTED,
            Capability.VECTOR_INDEX: Evidence.DOCUMENTED,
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
    """List providers offering a capability (documented or verified), best evidence first."""
    order = {Evidence.VERIFIED: 0, Evidence.DOCUMENTED: 1}
    offered = [
        (item.provider_id, item.evidence(capability))
        for item in PROVIDERS.values()
        if item.evidence(capability) in order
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


def gate(assessments: Iterable[Assessment], *, essential: bool, large: bool) -> Action:
    """Return the action that blocks this publication, or ``ok``.

    Pass the assessments of the providers the publication writes to.

    * Any figure at or above 95% (a lower bound or estimate included) blocks non-essential
      publications.
    * A large publication additionally needs every quota to be *measured* below 85%: an
      unknown, lower-bound or estimated figure does not establish that capacity exists.
    * Small publications are not blocked by unknown figures; callers report them.
    """
    worst = Action.OK
    for item in assessments:
        action = item.action
        if action is Action.STOP_NON_ESSENTIAL and not essential:
            return action
        if large and not item.confirms_capacity:
            worst = Action.RESTRICT_LARGE
    return worst
