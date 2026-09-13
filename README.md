# procwatch-cli

Watch a pid file and restart a command when the recorded process disappears.
The watcher polls the pid file, probes liveness with `os.kill(pid, 0)`, and
runs the restart command once that process is gone.

## Quick start

```sh
python -m procwatch.cli run run/app.pid --restart run/app
```

This checks `run/app.pid` every two seconds for thirty seconds and restarts
`run/app` the first time the recorded pid stops responding.

## Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `pid_file` | required | path to the pid file to watch |
| `--restart CMD...` | required | command line executed after the process exits |
| `--interval SEC` | `2.0` | seconds between liveness checks |
| `--timeout SEC` | `30.0` | total watch window before the run ends |
| `--max-restarts N` | `0` | stop after N restarts, `0` keeps watching |
| `--once` | off | single check, no polling loop |
| `--dry-run` | off | record the restart without running it |
| `--events PATH` | off | append JSON events, one per line |

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | process alive, restart succeeded, or watch window ended |
| `2` | usage error: bad interval, timeout, or restart count |
| `3` | pid file unreadable or the restart command failed |

## Sample run

```sh
$ python -m procwatch.cli run run/app.pid --restart run/app --once
restarted: 1 restart(s), 2 event(s)
```

With `--events run/procwatch.jsonl` every check appends a record:

```json
{"at": "2024-05-06T10:00:00+00:00", "detail": "111", "kind": "dead"}
{"at": "2024-05-06T10:00:00+00:00", "detail": "exit=0", "kind": "restart"}
```

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite injects a fake clock and a stub liveness probe, so no real process
is started during a test run.
