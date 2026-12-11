"""Unit tests for procwatch with a fake clock and stub probes."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from procwatch.cli import main
from procwatch.model import WatchSpec, parse_pid_file, process_alive
from procwatch.watcher import Watcher


class FakeClock:
    """Deterministic monotonic clock shared with the fake sleeper."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += max(seconds, 0.001)


class PidFileTest(unittest.TestCase):
    def test_reads_first_integer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.pid"
            path.write_text("4321\n", encoding="utf-8")
            record = parse_pid_file(path)
        self.assertEqual(record.pid, 4321)
        self.assertEqual(record.path, str(path))

    def test_rejects_blank_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.pid"
            path.write_text("\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_pid_file(path)

    def test_process_alive_rejects_non_positive(self) -> None:
        self.assertFalse(process_alive(0))
        self.assertFalse(process_alive(-5))


class WatcherTest(unittest.TestCase):
    def make_spec(self, pid_file: Path, **kwargs) -> WatchSpec:
        return WatchSpec(pid_file=pid_file, command=["run/app"], **kwargs)

    def test_restarts_once_when_process_disappears(self) -> None:
        clock = FakeClock()
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("111\n", encoding="utf-8")
            watcher = Watcher(
                self.make_spec(pid_file, interval=1.0, timeout=10.0, max_restarts=1),
                clock=clock,
                sleep=clock.sleep,
                alive=lambda pid: False,
                runner=lambda cmd: calls.append(cmd) or 0,
            )
            result = watcher.run()
        self.assertEqual(result.restarts, 1)
        self.assertEqual(calls, [["run/app"]])
        self.assertEqual(result.reason, "max-restarts")
        self.assertEqual([event.kind for event in result.events], ["dead", "restart"])

    def test_dry_run_skips_the_command(self) -> None:
        clock = FakeClock()
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("111\n", encoding="utf-8")
            watcher = Watcher(
                self.make_spec(pid_file, interval=1.0, timeout=10.0, max_restarts=1, dry_run=True),
                clock=clock,
                sleep=clock.sleep,
                alive=lambda pid: False,
                runner=lambda cmd: calls.append(cmd) or 0,
            )
            result = watcher.run()
        self.assertEqual(calls, [])
        self.assertEqual(result.restarts, 1)
        self.assertIn("restart-skipped", [event.kind for event in result.events])

    def test_once_stops_after_a_live_check(self) -> None:
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("222\n", encoding="utf-8")
            watcher = Watcher(
                self.make_spec(pid_file, once=True),
                clock=clock,
                sleep=clock.sleep,
                alive=lambda pid: True,
                runner=lambda cmd: 0,
            )
            result = watcher.run()
        self.assertEqual(result.reason, "alive")
        self.assertEqual(result.restarts, 0)

    def test_once_reports_failed_restart(self) -> None:
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("333\n", encoding="utf-8")
            watcher = Watcher(
                self.make_spec(pid_file, once=True),
                clock=clock,
                sleep=clock.sleep,
                alive=lambda pid: False,
                runner=lambda cmd: 7,
            )
            result = watcher.run()
        self.assertEqual(result.reason, "restart-failed")

    def test_missing_pid_file_is_reported(self) -> None:
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as tmp:
            watcher = Watcher(
                self.make_spec(Path(tmp) / "missing.pid"),
                clock=clock,
                sleep=clock.sleep,
                alive=lambda pid: True,
                runner=lambda cmd: 0,
            )
            result = watcher.run()
        self.assertEqual(result.reason, "pid-missing")


class CliTest(unittest.TestCase):
    def test_rejects_non_positive_interval(self) -> None:
        self.assertEqual(main(["run", "app.pid", "--restart", "run/app", "--interval", "0"]), 2)

    def test_requires_restart_command(self) -> None:
        with self.assertRaises(SystemExit):
            main(["run", "app.pid"])


if __name__ == "__main__":
    unittest.main()
