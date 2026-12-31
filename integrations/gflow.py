#!/usr/bin/env python3
"""Optional, guarded wrapper around the gflow CLI for omega-taskman.

Safety contract:
- Does nothing unless GFLOW_ENABLED=1. status (the default) is read-only:
  when disabled it only prints the disabled state and exits 0.
- Generation subcommands require ALL of: GFLOW_ENABLED=1, --yes, and
  --max-credits N (> 0). Before generating, gflow auth status must pass.
- Importing this module runs nothing. Generating requires an explicit call.
- --dry-run (after the gates) prints the would-be command and runs nothing.

Examples:
    python integrations/gflow.py status
    GFLOW_ENABLED=1 python integrations/gflow.py status
    GFLOW_ENABLED=1 python integrations/gflow.py image "a fox" --max-credits 1 --yes
    GFLOW_ENABLED=1 python integrations/gflow.py video "fox running" --max-credits 10 --yes
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys


def enabled() -> bool:
    return os.environ.get("GFLOW_ENABLED") == "1"


def disabled_message() -> str:
    return "gflow: disabled (set GFLOW_ENABLED=1 to enable)"


def _run(argv: list[str], timeout: float = 120.0) -> int:
    print("+ " + " ".join(argv))
    try:
        proc = subprocess.run(argv, timeout=timeout)
    except FileNotFoundError:
        print("gflow: error: gflow executable not found on PATH", file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired:
        print("gflow: error: command timed out", file=sys.stderr)
        return 2
    return proc.returncode


def check_auth() -> int:
    """Run gflow auth status --json; returns 0 only if it succeeds."""
    if shutil.which("gflow") is None:
        print("gflow: error: gflow executable not found on PATH", file=sys.stderr)
        return 2
    return _run(["gflow", "auth", "status", "--json"], timeout=60.0)


def cmd_status(_args) -> int:
    if not enabled():
        print(disabled_message())
        return 0
    return check_auth()


def _generation(argv: list[str], args) -> int:
    if not enabled():
        print(disabled_message(), file=sys.stderr)
        return 2
    if not args.yes:
        print("gflow: refused: generation requires --yes confirmation flag", file=sys.stderr)
        return 2
    if args.max_credits is None or args.max_credits <= 0:
        print("gflow: refused: generation requires --max-credits N with N > 0", file=sys.stderr)
        return 2
    full = argv + ["--max-credits", str(args.max_credits)]
    if args.dry_run:
        print("+ gflow auth status --json  (checked before generation)")
        print("+ " + " ".join(full) + "  [dry-run: not executed]")
        return 0
    rc = check_auth()
    if rc != 0:
        print(f"gflow: refused: gflow auth status failed (exit {rc}); run gflow auth login first", file=sys.stderr)
        return 2
    return _run(full)


def cmd_image(args) -> int:
    argv = ["gflow", "image", "t2i", args.prompt]
    if args.aspect:
        argv += ["--aspect", args.aspect]
    if args.count:
        argv += ["--count", str(args.count)]
    return _generation(argv, args)


def cmd_video(args) -> int:
    argv = ["gflow", "video", "t2v", args.prompt]
    if args.aspect:
        argv += ["--aspect", args.aspect]
    if args.out_file:
        argv += ["--out-file", args.out_file]
    return _generation(argv, args)


def _add_gen_args(p):
    p.add_argument("--max-credits", type=int, default=None, help="required credit cap, > 0")
    p.add_argument("--yes", action="store_true", help="required confirmation")
    p.add_argument("--dry-run", action="store_true", help="print the command instead of running it")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Optional guarded gflow wrapper (disabled unless GFLOW_ENABLED=1)")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("status", help="read-only: print auth/enabled status (default)")
    pi = sub.add_parser("image", help="text-to-image via gflow (needs --yes --max-credits)")
    pi.add_argument("prompt")
    pi.add_argument("--aspect", default=None)
    pi.add_argument("--count", type=int, default=None)
    _add_gen_args(pi)
    pi.set_defaults(func=cmd_image)
    pv = sub.add_parser("video", help="text-to-video via gflow (needs --yes --max-credits)")
    pv.add_argument("prompt")
    pv.add_argument("--aspect", default=None, choices=[None, "16:9", "9:16"])
    pv.add_argument("--out-file", default=None)
    _add_gen_args(pv)
    pv.set_defaults(func=cmd_video)
    args = p.parse_args(argv)
    if getattr(args, "func", None) is None:
        return cmd_status(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
