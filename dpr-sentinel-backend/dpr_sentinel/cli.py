"""Command line entry point.

  python -m dpr_sentinel.cli ingest  --project NAME file1.pdf file2.xlsx ...
  python -m dpr_sentinel.cli import  --project NAME records.json
  python -m dpr_sentinel.cli run     --project-id ID [--export xlsx|pdf|json]
  python -m dpr_sentinel.cli demo    # reconstructed NH-753B fixture -> reports in ./data/exports
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .service import DPRService

FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "nh753b_reconstructed.json"


def _print_run(run) -> None:
    print(f"\nRun {run.run_id}  input {run.input_hash}  rules {run.rules_version}")
    print("Machine-generated, pending officer review.\n")
    for o in run.observations:
        print(f"{o.id:5} {o.severity.value:9} {o.check_id:28} {o.statement}")
    print(f"\nPassed checks: {len(run.passed_checks)}")
    for p in run.passed_checks:
        print(f"  - {p.statement}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dpr-sentinel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ingest"); a.add_argument("--project", required=True); a.add_argument("files", nargs="+")
    b = sub.add_parser("import"); b.add_argument("--project", required=True); b.add_argument("file")
    c = sub.add_parser("run"); c.add_argument("--project-id", required=True); c.add_argument("--export")
    sub.add_parser("demo")
    args = ap.parse_args(argv)
    svc = DPRService()

    if args.cmd == "ingest":
        p = svc.create_project(args.project)
        for f in args.files:
            res = svc.upload_document(p["id"], f, Path(f).name)
            print(json.dumps(res, indent=1, default=str))
        print(f"project id: {p['id']}")
    elif args.cmd == "import":
        p = svc.create_project(args.project)
        payload = json.loads(Path(args.file).read_text())
        print(svc.import_records(p["id"], payload["records"] if isinstance(payload, dict) else payload))
        print(f"project id: {p['id']}")
    elif args.cmd in ("run", "demo"):
        if args.cmd == "demo":
            p = svc.create_project("NH-753B (reconstructed demo fixture)")
            svc.import_records(p["id"], json.loads(FIXTURE.read_text())["records"])
            pid = p["id"]
            fmts = ["xlsx", "pdf", "json"]
        else:
            pid, fmts = args.project_id, [args.export] if args.export else []
        run = svc.run(pid)
        _print_run(run)
        for fmt in fmts:
            data, _, name = svc.export(pid, run.run_id, fmt)
            out = svc.cfg.data_dir / "exports" / name
            out.write_bytes(data)
            print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
