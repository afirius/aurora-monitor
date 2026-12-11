"""Read weekly quotas through the signed-in local CLIs."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time


REFRESH_SECONDS = 300
MAX_AGE_SECONDS = 900
COMMAND_TIMEOUT = 20
WEEK_MINUTES = 7 * 24 * 60


@dataclass(frozen=True)
class WeeklyLimit:
    remaining: float
    resets_at: datetime


def _object(value):
    return value if isinstance(value, dict) else {}


def _finite_number(value):
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        return value
    return None


def _codex_weekly(payload):
    payload = _object(payload)
    buckets = _object(payload.get('rateLimitsByLimitId'))
    account = _object(buckets.get('codex')) or _object(payload.get('rateLimits'))
    for key in ('primary', 'secondary'):
        window = _object(account.get(key))
        if window.get('windowDurationMins') != WEEK_MINUTES:
            continue
        used = _finite_number(window.get('usedPercent'))
        stamp = _finite_number(window.get('resetsAt'))
        if used is not None and 0 <= used <= 100 and stamp is not None:
            try:
                return WeeklyLimit(100 - used, datetime.fromtimestamp(stamp, timezone.utc))
            except (ValueError, OverflowError, OSError):
                continue
    return None


def _antigravity_weekly(payload):
    command = _object(_object(payload).get('command'))
    groups = _object(command.get('data')).get('groups')
    limits = []
    for group in groups if isinstance(groups, list) else ():
        buckets = _object(group).get('buckets')
        for bucket in buckets if isinstance(buckets, list) else ():
            bucket = _object(bucket)
            fraction = _finite_number(bucket.get('remaining_fraction'))
            timestamp = bucket.get('reset_time')
            if (bucket.get('window') != 'weekly' or fraction is None or
                    not 0 <= fraction <= 1 or not isinstance(timestamp, str)):
                continue
            try:
                reset = datetime.fromisoformat(timestamp)
            except ValueError:
                continue
            if reset.tzinfo is not None:
                limits.append(WeeklyLimit(fraction * 100, reset))
    return min(limits, key=lambda limit: (limit.remaining, limit.resets_at), default=None)


def _read_rpc_output(stream, messages):
    try:
        for line in stream:
            try:
                message = _object(json.loads(line))
            except ValueError:
                continue
            if message.get('id') in (1, 2):
                messages.put(message)
    finally:
        messages.put({})


def _codex_read(executable, cwd):
    # Keep stdin open until the asynchronous account response arrives.
    with subprocess.Popen([executable, 'app-server', '--listen', 'stdio://'],
                          cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding='utf-8', errors='replace',
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
        messages = queue.Queue()
        reader = threading.Thread(target=_read_rpc_output, args=(process.stdout, messages), daemon=True)
        reader.start()
        deadline = time.monotonic() + COMMAND_TIMEOUT

        def send(message):
            process.stdin.write(json.dumps(message) + '\n')
            process.stdin.flush()

        def receive():
            return messages.get(timeout=max(0, deadline - time.monotonic())).get('result')

        try:
            send({'id': 1, 'method': 'initialize', 'params': {
                'clientInfo': {'name': 'aurora_monitor', 'version': '1'},
            }})
            if receive() is None:
                return None
            send({'method': 'initialized'})
            send({'id': 2, 'method': 'account/rateLimits/read'})
            return _codex_weekly(receive())
        finally:
            process.kill()
            reader.join()


def _antigravity_read(executable, cwd):
    result = subprocess.run([executable, 'usage', '--json'], cwd=cwd, check=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, encoding='utf-8', errors='replace',
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                            timeout=COMMAND_TIMEOUT)
    return _antigravity_weekly(json.loads(result.stdout))


def read_weekly(provider):
    home = Path.home()
    local = Path(os.environ.get('LOCALAPPDATA') or home / 'AppData' / 'Local')
    if provider == 'codex':
        commands = (local / 'Programs' / 'OpenAI' / 'Codex' / 'bin' / 'codex.exe',
                    shutil.which('codex.exe' if os.name == 'nt' else 'codex'))
        read = _codex_read
    else:
        commands = (home / '.gemini' / 'bin' / 'agy.exe', local / 'agy' / 'bin' / 'agy.exe',
                    shutil.which('agy.exe' if os.name == 'nt' else 'agy'))
        read = _antigravity_read
    for command in dict.fromkeys(Path(command) for command in commands if command):
        if not command.is_file():
            continue
        try:
            return read(str(command), home)
        except (OSError, subprocess.SubprocessError, ValueError, queue.Empty):
            continue
    return None
