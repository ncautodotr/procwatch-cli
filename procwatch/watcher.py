"""Polling loop that restarts a command when its pid file goes stale."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, List, Optional, Sequence

from .model import WatchEvent, WatchSpec, parse_pid_file, process_alive


def utc_now() -> str:
    """Timestamp helper kept separate so tests can reason about ordering."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class WatchResult:
    """Outcome of a single watcher run."""

    events: List[WatchEvent] = field(default_factory=list)
    restarts: int = 0
    reason: str = "timeout"

    def summary(self) -> str:
        return f"{self.reason}: {self.restarts} restart(s), {len(self.events)} event(s)"


class Watcher:
    """Watch one pid file and restart the configured command on exit."""

    def __init__(
        self,
        spec: WatchSpec,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        runner: Optional[Callable[[Sequence[str]], int]] = None,
        alive: Callable[[int], bool] = process_alive,
        emit: Optional[Callable[[WatchEvent], None]] = None,
    ) -> None:
        self.spec = spec.validated()
        self._clock = clock
        self._sleep = sleep
        self._runner = runner or self._run_command
        self._alive = alive
        self._emit = emit
        self._events: List[WatchEvent] = []

    @staticmethod
    def _run_command(command: Sequence[str]) -> int:
        return subprocess.run(list(command), check=False).returncode

    def _record(self, kind: str, detail: str) -> WatchEvent:
        event = WatchEvent(kind=kind, detail=detail, at=utc_now())
        self._events.append(event)
        if self._emit is not None:
            self._emit(event)
        return event

    def _restart(self) -> int:
        if self.spec.dry_run:
            self._record("restart-skipped", "dry run")
            return 0
        code = self._runner(list(self.spec.command))
        self._record("restart", f"exit={code}")
        return code

    def run(self) -> WatchResult:
        """Poll until the timeout, the restart cap, or a single-check run."""
        start = self._clock()
        restarts = 0
        reason = "timeout"
        while True:
            if self._clock() - start >= self.spec.timeout:
                break
            try:
                record = parse_pid_file(self.spec.pid_file)
            except (OSError, ValueError) as exc:
                self._record("pid-missing", str(exc))
                reason = "pid-missing"
                break
            if self._alive(record.pid):
                self._record("alive", str(record.pid))
                if self.spec.once:
                    reason = "alive"
                    break
                self._sleep(self.spec.interval)
                continue
            self._record("dead", str(record.pid))
            code = self._restart()
            restarts += 1
            if self.spec.once:
                reason = "restarted" if code == 0 else "restart-failed"
                break
            if self.spec.max_restarts and restarts >= self.spec.max_restarts:
                reason = "max-restarts"
                break
            self._sleep(self.spec.interval)
        return WatchResult(events=list(self._events), restarts=restarts, reason=reason)
