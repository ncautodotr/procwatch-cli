"""Command line entry point for procwatch."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Optional, Sequence

from .model import WatchEvent, WatchSpec
from .watcher import Watcher

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_FAILED = 3
FAILURE_REASONS = {"pid-missing", "restart-failed"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="procwatch",
        description="Restart a command when the process behind a pid file disappears.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="watch one pid file")
    run.add_argument("pid_file", type=Path, help="pid file to watch")
    run.add_argument(
        "--restart",
        nargs="+",
        required=True,
        metavar="CMD",
        help="command line executed after the process exits",
    )
    run.add_argument("--interval", type=float, default=2.0, help="seconds between checks")
    run.add_argument("--timeout", type=float, default=30.0, help="total watch window in seconds")
    run.add_argument("--max-restarts", type=int, default=0, help="0 keeps watching")
    run.add_argument("--once", action="store_true", help="check once and exit")
    run.add_argument("--dry-run", action="store_true", help="log restarts without running them")
    run.add_argument("--events", type=Path, help="append JSON events to this file")
    return parser


def event_writer(path: Optional[Path]) -> Optional[Callable[[WatchEvent], None]]:
    """Build an append-only JSON lines sink, or None when disabled."""
    if path is None:
        return None

    def emit(event: WatchEvent) -> None:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(event.to_json() + "\n")

    return emit


def build_spec(args: argparse.Namespace) -> WatchSpec:
    return WatchSpec(
        pid_file=args.pid_file,
        command=list(args.restart),
        interval=args.interval,
        timeout=args.timeout,
        max_restarts=args.max_restarts,
        once=args.once,
        dry_run=args.dry_run,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        spec = build_spec(args).validated()
    except ValueError as exc:
        print(f"procwatch: {exc}", file=sys.stderr)
        return EXIT_USAGE
    result = Watcher(spec, emit=event_writer(args.events)).run()
    print(result.summary())
    if result.reason in FAILURE_REASONS:
        return EXIT_FAILED
    return EXIT_OK
