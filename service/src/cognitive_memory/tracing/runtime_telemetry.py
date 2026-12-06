"""Content-free request windows and host resource samples for U3."""
from collections import deque
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from hmac import digest
import re
from secrets import token_bytes
from threading import Lock
from time import perf_counter
from uuid import uuid4

from cognitive_memory.cognition.learning_preview import POLICY_VERSION
from cognitive_memory.cognition.runtime_control import ControlPolicy, Fraction, Resources, RuntimeWindow, maintenance_quota
from cognitive_memory.tracing.cost_ledger import UsageLedger

CONTROL = ControlPolicy(
    POLICY_VERSION, Resources(100, 100, 100), Resources(25, 20, 20), Resources(1, 10, 10),
    250, 10, 0, .35, timedelta(seconds=15), 1, (0, 1), 1, 1, 1, 1, 1,
)


def _hardware(path, previous):
    try:
        import psutil
        cpu = psutil.cpu_times()
        disk = psutil.disk_io_counters()
        now = perf_counter()
        cpu_total = sum(getattr(cpu, f, 0) for f in ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal"))
        current = (now, cpu_total, cpu.idle + getattr(cpu, "iowait", 0), disk.read_time + disk.write_time)
        if previous is None:
            return current, None
        interval, total, idle, io_time = (a - b for a, b in zip(current, previous))
        if interval <= 0 or total <= 0 or idle < 0 or io_time < 0:
            return current, None
        mem = psutil.virtual_memory()
        space = psutil.disk_usage(str(path.parent))
        bound = lambda share: max(0, min(100, round(share)))
        return current, Resources(bound(100 * (1 - idle / total)), bound(mem.percent),
                                  max(bound(io_time / (interval * 10)), bound(space.percent)))
    except (ImportError, OSError, AttributeError, ValueError):
        return None, None


class RuntimeTelemetry:
    def __init__(self, db, *, sampler=_hardware):
        self.ledger = UsageLedger(db)
        self.path = db.path
        self.sampler = sampler
        self.secret = token_bytes(32)
        self.lock = Lock()
        self.foreground = 0
        self.generation = 0
        self._dropped = 0
        self._requests = deque(maxlen=1024)
        self._windows = deque(maxlen=32)
        self._previous = None
        self._edge = datetime.now(timezone.utc)

    def begin(self, *, foreground=True):
        if foreground:
            with self.lock:
                self.foreground += 1
                self.generation += 1
        return uuid4().hex, perf_counter()

    def finish(self, stamp, *, status, foreground=True, tool_header=None):
        request_id, start = stamp
        elapsed = (perf_counter() - start) * 1000
        if foreground:
            with self.lock:
                self.foreground -= 1
                self._requests.append((datetime.now(timezone.utc), elapsed, status >= 400))
        tool_id = None
        if isinstance(tool_header, str) and re.fullmatch(r"[0-9a-f]{32}", tool_header):
            tool_id = digest(self.secret, tool_header.encode("ascii"), "sha256").hex()[:32]
        return {"request_id": request_id, "run_id": tool_id or request_id,
                "stage": "tool" if tool_id else "request", "elapsed": elapsed,
                "evaluated": 1, "successful": int(200 <= status < 400)}

    def measure(self, request_id, *, run_id, stage, elapsed, evaluated, successful):
        try:
            self.ledger.record_runtime_trace(request_id=request_id, run_id=run_id, stage=stage,
                                             duration_ms=elapsed, evaluated=evaluated, successful=successful,
                                             policy_version=POLICY_VERSION)
        except Exception:
            # Foreground availability is independent of an unavailable operations ledger.
            with self.lock:
                self._dropped += 1

    def fence(self):
        with self.lock:
            return self.generation, self.foreground

    def quota(self, depth):
        with self.lock:
            now = datetime.now(timezone.utc)
            self._previous, pressure = self.sampler(self.path, self._previous)
            rows = [row for row in self._requests if now - row[0] <= timedelta(seconds=15)]
            elapsed = sorted(row[1] for row in rows)
            p95 = elapsed[(95 * len(elapsed) + 99) // 100 - 1] if len(elapsed) >= 3 else None
            start = self._edge
            if now <= start:
                now = start + timedelta(microseconds=1)
            window = RuntimeWindow(
                uuid4().hex, POLICY_VERSION, start, now, pressure, p95, None, None,
                depth, depth, None, Fraction(sum(row[2] for row in rows), len(rows)), None, None, None,
                request_slots=Fraction(min(self.foreground, 1), 1),
            )
            self._windows.append(window)
            self._edge = now
            result = maintenance_quota(tuple(self._windows), CONTROL, now=now, mode="ewma")
            return {**asdict(result), "valid_until": result.valid_until.isoformat(),
                    "hardware_pressure": asdict(pressure) if pressure else None, "foreground_p95_ms": p95,
                    "foreground_evaluated": len(rows), "foreground_inflight": self.foreground,
                    "trace_write_failures": self._dropped, "failures": sum(row[2] for row in rows)}

    def safe_run_id(self, task_id):
        return sha256(task_id.encode("ascii")).hexdigest()[:32]
