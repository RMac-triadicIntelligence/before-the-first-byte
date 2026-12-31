# Copyright 2026 Soulshine | BUSL-1.1 | See LICENSE
"""120 seconds of elapsed time. Simulated time of day begins at 09:00."""
import json
import time
from gate import Trial, SIZE


def run():
    def elapsed():
        return round(time.monotonic() - start, 6)

    def at(t):
        time.sleep(max(0, t - (time.monotonic() - start)))

    jobs = {key: Trial(mode, elapsed) for key, mode in
            [("revoked", "ordered"), ("stale", "cached"), ("valid", "ordered")]}
    start = time.monotonic()
    for job in jobs.values():
        for op in ("+A", "+B", "check"):
            job.change(op)
    at(60)
    for name in ("revoked", "stale"):
        jobs[name].change("-B")
    at(120)
    for job in jobs.values():
        job.pump()
    rows = {name: job.finish() for name, job in jobs.items()}
    for name, row in rows.items():
        if row["receiver"]["bytes"] != (0 if name == "revoked" else SIZE):
            raise RuntimeError(name)
        for t, op, _ in row["events"]:
            target = {"-B": 60, "attempt": 120, "+A": 0, "+B": 0, "check": 0}.get(op)
            if target is not None and not target <= t < target + 1:
                raise RuntimeError("timing outside tolerance")
    if rows["revoked"]["write_attempts"] != 0:
        raise RuntimeError("write attempted")
    return rows


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
