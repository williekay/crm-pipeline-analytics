"""CLI: seed | create | list | show | advance | dashboard | stale |
import-csv | export | serve."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import serve
from .config import Config
from .errors import PipelineError
from .service import PipelineService, dumps


def build_parser():
    parser = argparse.ArgumentParser(prog="crm-pipeline-analytics",
                                     description="CRM pipeline analytics")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed", help="load the synthetic sample fixture")
    seed.add_argument("--count", type=int, default=120)
    seed.add_argument("--seed", type=int, default=42)
    create = sub.add_parser("create", help="create a deal from a JSON body")
    create.add_argument("json_body")
    listing = sub.add_parser("list")
    listing.add_argument("--limit", type=int, default=50)
    listing.add_argument("--offset", type=int, default=0)
    listing.add_argument("--stage"); listing.add_argument("--source")
    listing.add_argument("--owner")
    show = sub.add_parser("show"); show.add_argument("deal_id")
    advance = sub.add_parser("advance")
    advance.add_argument("deal_id"); advance.add_argument("stage")
    advance.add_argument("--on")
    dashboard = sub.add_parser("dashboard"); dashboard.add_argument("--as-of")
    dashboard.add_argument("--stale-days", type=int)
    stale = sub.add_parser("stale"); stale.add_argument("--as-of")
    stale.add_argument("--stale-days", type=int)
    import_csv = sub.add_parser("import-csv"); import_csv.add_argument("file")
    sub.add_parser("export", help="print deals as CSV")
    serve_cmd = sub.add_parser("serve")
    serve_cmd.add_argument("--host"); serve_cmd.add_argument("--port", type=int)
    return parser


def main(argv=None, service=None):
    args = build_parser().parse_args(argv)
    config = Config.from_env()
    if args.command == "serve":  # pragma: no cover
        serve(args.host or config.host, args.port or config.port, service=service)
        return 0
    owned = service is None
    service = service or PipelineService.from_config(config)
    try:
        if args.command == "seed":
            print(dumps(service.seed(args.count, args.seed)))
        elif args.command == "create":
            try:
                body = json.loads(args.json_body)
            except json.JSONDecodeError as exc:
                print(f"error: invalid JSON: {exc}", file=sys.stderr)
                return 2
            print(dumps(service.create(body)))
        elif args.command == "list":
            print(dumps(service.list(args.limit, args.offset, args.stage,
                                     args.source, args.owner)))
        elif args.command == "show":
            print(dumps(service.get(args.deal_id)))
        elif args.command == "advance":
            print(dumps(service.advance(args.deal_id, args.stage, args.on)))
        elif args.command == "dashboard":
            print(dumps(service.dashboard(args.as_of, args.stale_days)))
        elif args.command == "stale":
            print(dumps(service.stale(args.as_of, args.stale_days)))
        elif args.command == "import-csv":
            print(dumps(service.import_csv(
                Path(args.file).read_text(encoding="utf-8"))))
        elif args.command == "export":
            print(service.export_csv(), end="")
    except (PipelineError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        if owned:
            service.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
