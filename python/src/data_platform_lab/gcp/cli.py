"""``data-platform-lab gcp``, ``bigquery`` and ``firestore``: checks, health, probes, queries.

Every command prints one JSON document and never an access token or credential file. ``gcp
check`` reads no credentials and contacts nothing. Every other command loads Application
Default Credentials, reads the project's actual billing state and applies the billing
policy before it touches BigQuery or Firestore. Exit codes: 0 success, 2 configuration,
3 Google Cloud API, 4 refused by policy.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from data_platform_lab.config.environment import default_root
from data_platform_lab.config.gcp import (
    credential_like_names,
    resolve_bigquery,
    resolve_federation,
    resolve_firestore,
    resolve_inactive,
    resolve_project,
)
from data_platform_lab.gcp import capabilities
from data_platform_lab.gcp.bigquery import MAX_ROWS
from data_platform_lab.gcp.firestore import MAX_READ, OPERATORS
from data_platform_lab.gcp.project import read_project
from data_platform_lab.gcp.runtime import Hooks, Session, run
from data_platform_lab.publishing.cli_support import EXIT_REJECTED, emit

SERVICES = ("bigquery", "firestore")


def _parameters(raw: str | None) -> list[object] | dict[str, object] | None:
    """``--params``: a JSON array (positional ``?``) or object (named ``@name``) of scalars."""
    if raw is None:
        return None
    value = json.loads(raw)
    items = value.values() if isinstance(value, dict) else value
    if not isinstance(value, list | dict) or any(
        isinstance(item, list | dict) or item is None for item in items
    ):
        raise ValueError("--params must be a JSON array or object of non-null scalars.")
    return value


def _jsonable_row(row: tuple[object, ...]) -> list[object]:
    return [item if isinstance(item, str | int | float | bool) else str(item) for item in row]


def gcp_main(
    argv: list[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    hooks: Hooks | None = None,
) -> None:
    """``gcp check | auth | health | capabilities``."""
    parser = argparse.ArgumentParser(prog="data-platform-lab gcp", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Validate settings; no credentials, no network.")
    commands.add_parser("auth", help="Load ADC, refresh it, and read project and billing.")
    health = commands.add_parser("health", help="Read-only health of BigQuery and Firestore.")
    health.add_argument("--service", choices=(*SERVICES, "all"), default="all")
    health.add_argument("--output", type=Path)
    probes = commands.add_parser("capabilities", help="Documented versus verified capabilities.")
    probes.add_argument("--service", choices=(*SERVICES, "all"), default="all")
    probes.add_argument(
        "--write-probes",
        action="store_true",
        help="Also write, page, transact and delete three Firestore probe documents.",
    )
    probes.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    root = default_root(environ)
    active = hooks or Hooks()
    sessions: list[Session] = []

    def open_session() -> Session:
        session = Session(resolve_project(environ=environ, root=root), active)
        sessions.append(session)
        return session

    def body() -> None:
        if args.command == "check":
            project = resolve_project(environ=environ, root=root)
            report: dict[str, object] = {"status": "valid", **project.describe()}
            report["federation"] = resolve_federation(environ=environ, root=root).describe()
            report["bigquery"] = resolve_bigquery(environ=environ, root=root).describe()
            report["firestore"] = resolve_firestore(environ=environ, root=root).describe()
            report["inactive"] = resolve_inactive(environ=environ, root=root).describe()
            flagged = credential_like_names(root)
            report["credential_like_names_in_env_file"] = flagged
            if flagged:
                report["status"] = "policy-violation"
            emit(report)
            if flagged:
                raise SystemExit(EXIT_REJECTED)  # Names only were reported, never values.
            return
        session = open_session()
        authenticated = session.verify()
        identity = read_project(session.transport, session.project)
        billing, warnings = session.billing(write=False)
        report = {
            **session.project.describe(),
            "authentication": authenticated,
            **identity,
            **billing.describe(),
            "warnings": warnings,
        }
        if args.command == "auth":
            emit({"status": "authenticated", **report})
            return
        services = SERVICES if args.service == "all" else (args.service,)
        if args.command == "health":
            if "bigquery" in services:
                adapter = session.bigquery(resolve_bigquery(environ=environ, root=root))
                report["bigquery"] = {**adapter.health(), "dataset": adapter.dataset()}
            if "firestore" in services:
                store = session.firestore(resolve_firestore(environ=environ, root=root))
                report["firestore"] = {**store.health(), "database": store.database()}
            emit({"status": "healthy", **report}, args.output)
            return
        results: list[capabilities.ProbeResult] = []
        if "bigquery" in services:
            adapter = session.bigquery(resolve_bigquery(environ=environ, root=root))
            results.extend(capabilities.bigquery_probes(adapter))
        if "firestore" in services:
            if args.write_probes:
                session.billing(write=True)  # Writes fail closed unless billing is readable.
            store = session.firestore(resolve_firestore(environ=environ, root=root))
            results.extend(capabilities.firestore_probes(store, write_probes=args.write_probes))
        described = capabilities.CapabilityReport(tuple(results)).describe()
        emit({**report, **described}, args.output)
        if described["status"] == "failed":
            raise SystemExit(EXIT_REJECTED)

    run(body, sessions)


def bigquery_main(
    argv: list[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    hooks: Hooks | None = None,
) -> None:
    """``bigquery inspect | query-plan | query``."""
    parser = argparse.ArgumentParser(prog="data-platform-lab bigquery", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    look = commands.add_parser("inspect", help="Dataset metadata, tables and schemas.")
    look.add_argument("--schemas", action="store_true", help="Include each table's columns.")
    look.add_argument("--output", type=Path)
    plan = commands.add_parser("query-plan", help="Dry run: statement type and byte estimate.")
    plan.add_argument("--sql", required=True)
    plan.add_argument("--params", help="JSON array (?) or object (@name) of scalar values.")
    query = commands.add_parser("query", help="Run one read-only SELECT under the byte ceiling.")
    query.add_argument("--sql", required=True)
    query.add_argument("--params", help="JSON array (?) or object (@name) of scalar values.")
    query.add_argument("--max-rows", type=int, default=100)
    query.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    root = default_root(environ)
    active = hooks or Hooks()
    sessions: list[Session] = []

    def body() -> None:
        settings = resolve_bigquery(environ=environ, root=root)
        session = Session(settings.project, active)
        sessions.append(session)
        billing, warnings = session.billing(write=False)
        adapter = session.bigquery(settings)
        context: dict[str, object] = {
            "project": settings.project.project_id,
            "dataset": settings.dataset,
            "location": settings.location,
            "mode": settings.mode,
            **billing.describe(),
            "warnings": warnings,
        }
        if args.command == "inspect":
            tables = adapter.tables()
            if args.schemas:
                for item in tables:
                    item["columns"] = [
                        {"name": name, "type": kind, "mode": mode}
                        for name, kind, mode in adapter.schema(str(item["table"]))
                    ]
            emit(
                {"status": "inspected", **context, **adapter.dataset(), "tables": tables},
                args.output,
            )
        elif args.command == "query-plan":
            found = adapter.dry_run(args.sql, _parameters(args.params))
            emit({"status": "planned", **context, "plan": found.describe()})
        else:
            if not 1 <= args.max_rows <= MAX_ROWS:
                raise ValueError(f"--max-rows must be from 1 to {MAX_ROWS}.")
            result = adapter.query(args.sql, _parameters(args.params), max_rows=args.max_rows)
            emit(
                {
                    "status": "queried",
                    **context,
                    "plan": result.plan.describe(),
                    "job": result.job.describe(),
                    "columns": list(result.columns),
                    "rows": [_jsonable_row(row) for row in result.rows],
                    "truncated": result.truncated,
                },
                args.output,
            )

    run(body, sessions)


def _filters(raw: list[list[str]] | None) -> list[tuple[str, str, object]]:
    """``--where FIELD OP JSON_VALUE`` (repeatable)."""
    filters: list[tuple[str, str, object]] = []
    for field_path, operator, value in raw or []:
        if operator not in OPERATORS:
            raise ValueError(f"--where operator must be one of {', '.join(sorted(OPERATORS))}.")
        parsed: Any = json.loads(value)
        filters.append((field_path, operator, parsed))
    return filters


def firestore_main(
    argv: list[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    hooks: Hooks | None = None,
) -> None:
    """``firestore inspect | query``."""
    parser = argparse.ArgumentParser(prog="data-platform-lab firestore", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    look = commands.add_parser("inspect", help="Database metadata, collections, publications.")
    look.add_argument(
        "--counts",
        action="store_true",
        help="Count documents per collection (one read per 1,000 index entries each).",
    )
    look.add_argument("--output", type=Path)
    query = commands.add_parser("query", help="One bounded, filtered, ordered page.")
    query.add_argument("--collection", required=True)
    query.add_argument("--where", nargs=3, action="append", metavar=("FIELD", "OP", "JSON"))
    query.add_argument("--order-by")
    query.add_argument("--descending", action="store_true")
    query.add_argument("--limit", type=int, default=20)
    query.add_argument("--after", help="The last document ID of the previous page.")
    query.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    root = default_root(environ)
    active = hooks or Hooks()
    sessions: list[Session] = []

    def body() -> None:
        settings = resolve_firestore(environ=environ, root=root)
        session = Session(settings.project, active)
        sessions.append(session)
        billing, warnings = session.billing(write=False)
        store = session.firestore(settings)
        context: dict[str, object] = {
            "project": settings.project.project_id,
            "database": settings.database,
            **billing.describe(),
            "warnings": warnings,
        }
        if args.command == "inspect":
            names = store.collection_names()
            collections: list[dict[str, object]] = [{"collection": name} for name in names]
            if args.counts:
                for item in collections:
                    item["documents"] = store.count(str(item["collection"]))
            emit(
                {
                    "status": "inspected",
                    **context,
                    "metadata": store.database(),
                    "collections": collections,
                    "publications": store.ledger() if "dpl_publications" in names else [],
                },
                args.output,
            )
        else:
            if not 1 <= args.limit <= MAX_READ:
                raise ValueError(f"--limit must be from 1 to {MAX_READ}.")
            page = store.query(
                args.collection,
                filters=_filters(args.where),
                order_by=args.order_by,
                descending=args.descending,
                limit=args.limit,
                after=args.after,
            )
            emit({"status": "queried", **context, **page.describe()}, args.output)

    run(body, sessions)
