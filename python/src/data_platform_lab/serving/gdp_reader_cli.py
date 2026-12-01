"""Serve one exact accepted GDP Gold vintage on numeric IPv4 loopback."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from data_platform_lab.serving.gdp_postgres import load_gold, prepare_publication
from data_platform_lab.serving.gdp_reader import GDPReader


def main(argv: list[str] | None = None) -> None:
    """Use only the dedicated reader DSN, and validate local evidence before serving."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target-id", required=True)
    parser.add_argument("--vintage-sha256", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--handoff-dir", type=Path, required=True)
    parser.add_argument("--silver-receipt", type=Path, required=True)
    parser.add_argument("--silver-root", type=Path, default=Path("../data/silver"))
    parser.add_argument("--gold-receipt", type=Path, required=True)
    parser.add_argument("--gold-root", type=Path, default=Path("../data/gold"))
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    dsn = os.environ.get("DPL_GDP_POSTGRES_READER_DSN")
    if not dsn or not dsn.strip():
        parser.error("Set the dedicated DPL_GDP_POSTGRES_READER_DSN.")
    try:
        # Keep optional FastAPI and DuckDB imports out of the unified CLI's base import.
        import uvicorn

        from data_platform_lab.serving.gdp_reader_api import create_app

        plan = prepare_publication(
            args.sources,
            args.handoff_dir,
            args.silver_receipt,
            args.silver_root,
            args.gold_receipt,
            args.gold_root,
            args.vintage_sha256,
        )
        reader = GDPReader(plan, load_gold(plan), dsn=dsn, target_id=args.target_id)
    except ModuleNotFoundError:
        parser.exit(2, "Install the serving extra: poetry install --extras serving\n")
    except Exception:
        parser.exit(1, "Cannot validate the selected local Gold vintage or reader settings.\n")
    # No public binding, forwarding headers, reload or implicit deployment.
    uvicorn.run(create_app(reader), host="127.0.0.1", port=args.port, proxy_headers=False)


if __name__ == "__main__":
    main()
