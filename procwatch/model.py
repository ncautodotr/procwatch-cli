"""Data model shared by the procwatch watcher and CLI."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


class PidFileError(ValueError):
    """Raised when a pid file cannot be interpreted."""


@dataclass(frozen=True)
class PidRecord:
    """A parsed pid file snapshot."""

    pid: int
    path: str
    raw: str

    def as_dict(self) -> dict:
        return {"pid": self.pid, "path": self.path}


def parse_pid_file(path: Path) -> PidRecord:
    """Return the first positive integer found in a pid file."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    token = lines[0].split()[0] if lines else ""
    if not token.isdigit():
        raise PidFileError(f"no pid in {path}")
    pid = int(token)
    if pid <= 0:
        raise PidFileError(f"pid must be positive in {path}")
    return PidRecord(pid=pid, path=str(path), raw=text)


def process_alive(pid: int) -> bool:
    """Return True when the pid exists and can be signalled."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass
class WatchSpec:
    """Everything the polling loop needs to watch one pid file."""

    pid_file: Path
    command: Sequence[str]
    interval: float = 2.0
    timeout: float = 30.0
    max_restarts: int = 0
    once: bool = False
    dry_run: bool = False

    def validated(self) -> "WatchSpec":
        if self.interval <= 0:
            raise ValueError("interval must be positive")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")
        if self.max_restarts < 0:
            raise ValueError("max_restarts must be zero or greater")
        if not self.command:
            raise ValueError("restart command is empty")
        return self


@dataclass(frozen=True)
class WatchEvent:
    """One observation produced during a watch run."""

    kind: str
    detail: str
    at: str

    def to_json(self) -> str:
        payload = {"kind": self.kind, "detail": self.detail, "at": self.at}
        return json.dumps(payload, sort_keys=True)
