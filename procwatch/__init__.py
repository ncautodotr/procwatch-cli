"""procwatch: restart a command when a pid file goes stale."""

from .model import PidRecord, WatchEvent, WatchSpec, parse_pid_file, process_alive
from .watcher import WatchResult, Watcher

__all__ = [
    "PidRecord",
    "WatchEvent",
    "WatchResult",
    "WatchSpec",
    "Watcher",
    "parse_pid_file",
    "process_alive",
]

__version__ = "0.1.0"
