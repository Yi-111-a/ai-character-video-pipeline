"""Command-line interface (SPEC.md s.18).

    python -m app doctor
    python -m app install-models [--only NAME ...]
    python -m app generate --config examples/demo.yaml [--job-id ID]
    python -m app resume --job-id ID
    python -m app stage  --job-id ID --from ai_render [--force]
    python -m app verify --job-id ID
    python -m app list-providers
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .config import Config, load_config
from .engine import Engine, Job


def _print_job(job: Job) -> None:
    print(f"\njob_id : {job.job_id}")
    print(f"state  : {job.state}")
    key = ["mesh_clean", "skeleton_json", "motion_json", "animated_glb",
           "reference_rgb_mp4", "ai_video_mp4", "final_video"]
    for k in key:
        if k in job.artifacts:
            print(f"  {k}: {job.artifacts[k]}")


def cmd_doctor(args) -> int:
    from .doctor import run_doctor, print_summary
    print_summary(run_doctor(write=True))
    return 0


def cmd_install_models(args) -> int:
    from .models import download_models
    download_models(only=args.only)
    return 0


def cmd_generate(args) -> int:
    cfg = load_config(args.config)
    engine = Engine(cfg)
    job = engine.create_job(args.job_id)
    print(f"created job {job.job_id} (config={cfg.source})")
    job = engine.run(job, force=args.force)
    _print_job(job)
    return 0


def cmd_resume(args) -> int:
    job = Job.load(args.job_id)
    cfg = Config(data=job.config)
    job = Engine(cfg).run(job)
    _print_job(job)
    return 0


def cmd_stage(args) -> int:
    job = Job.load(args.job_id)
    cfg = Config(data=job.config)
    job = Engine(cfg).run(job, from_stage=getattr(args, "from"), force=args.force)
    _print_job(job)
    return 0


def cmd_verify(args) -> int:
    from .verify import verify_job
    report = verify_job(args.job_id)
    print(json.dumps({"job_id": report["job_id"], "state": report["state"],
                      "passed": report["passed"], "total": report["total"],
                      "ok": report["ok"]}, indent=2))
    for c in report["checks"]:
        if not c["ok"]:
            print(f"  FAIL {c['check']}: {c['detail']}")
    return 0 if report["ok"] else 2


def cmd_list_providers(args) -> int:
    from .providers.base import list_providers, get_provider
    for (kind, name) in sorted(list_providers().keys()):
        try:
            ok, why = get_provider(kind, name).available()
        except Exception as e:
            ok, why = False, str(e)
        print(f"{'OK ' if ok else '-- '}{kind}:{name}  ({why})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="app", description="AI Character Video Pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check environment").set_defaults(func=cmd_doctor)

    pm = sub.add_parser("install-models", help="download configured models")
    pm.add_argument("--only", nargs="*", default=None)
    pm.set_defaults(func=cmd_install_models)

    pg = sub.add_parser("generate", help="run the full pipeline")
    pg.add_argument("--config", required=True)
    pg.add_argument("--job-id", default=None)
    pg.add_argument("--force", action="store_true")
    pg.set_defaults(func=cmd_generate)

    pr = sub.add_parser("resume", help="resume a job from its last state")
    pr.add_argument("--job-id", required=True)
    pr.set_defaults(func=cmd_resume)

    ps = sub.add_parser("stage", help="re-run from a given stage")
    ps.add_argument("--job-id", required=True)
    ps.add_argument("--from", required=True, dest="from")
    ps.add_argument("--force", action="store_true")
    ps.set_defaults(func=cmd_stage)

    pv = sub.add_parser("verify", help="validate job outputs")
    pv.add_argument("--job-id", required=True)
    pv.set_defaults(func=cmd_verify)

    sub.add_parser("list-providers", help="list providers + availability").set_defaults(
        func=cmd_list_providers)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    return args.func(args)
