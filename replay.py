# Copyright 2026 Soulshine | BUSL-1.1 | See LICENSE
"""Deterministic schedules in logical seconds, plus genuine contention."""
from concurrent.futures import ThreadPoolExecutor
import json
import threading
from gate import Trial, CHUNK, SIZE

AB = [(0, "+A"), (0, "+B"), (0, "check")]
REV = [(60, "-B"), (120, "send")]
FULL = ("DONE", SIZE)
ZERO = ("DENY", 0)
WAIT = ("HOLD", 0)
PART = ("DENY", CHUNK)
CASES = [
    ("revoked", "ordered", AB + REV, ZERO),
    ("cached_control", "cached", AB + REV, FULL),
    ("valid", "ordered", AB + [(120, "send")], FULL),
    ("missing_B", "ordered", [(0, "+A"), (120, "send")], ZERO),
    ("duplicate_A", "ordered", [(0, "+A"), (0, "+A"), (120, "send")], ZERO),
    ("withdraw_A", "ordered", AB + [(60, "-A"), (120, "send")], ZERO),
    ("unreachable", "ordered", AB + [(119, "offline"), (120, "send")], WAIT),
    ("hold_resume", "ordered", AB + [(119, "offline"), (120, "send"),
                                      (125, "online"), (126, "send")], FULL),
    ("hold_revoke", "ordered", AB + [(119, "offline"), (120, "send"),
                                      (121, "-B"), (125, "online"), (126, "send")], ZERO),
    ("same_tick_revoke_first", "ordered", AB + [(120, "-B"), (120, "send")], ZERO),
    ("same_tick_write_first", "ordered", AB + [(120, "one"), (120, "-B"), (120, "send")], PART),
    ("late_revoke", "ordered", AB + [(120, "one"), (121, "-B"), (122, "send")], PART),
    ("check_gap_control", "precheck", AB + [(119, "check"), (119.99, "-B"), (120, "send")], FULL),
    ("check_gap_ordered", "ordered", AB + [(119, "check"), (119.99, "-B"), (120, "send")], ZERO),
    # The operator's external intent does not change the gate's local state.
    ("unreported_withdrawal", "ordered", AB + [(60, "intent_only"), (120, "send"),
                                               (121, "-B")], FULL),
]


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def replay():
    records = {}
    for name, mode, schedule, expected in CASES:
        job = Trial(mode, lambda: t)
        for t, op in schedule:
            if op in ("one", "send"):
                job.pump(one=op == "one")
            elif op == "intent_only":
                job.record(op)
            else:
                job.change(op)
        row = job.finish()
        require((row["result"], row["receiver"]["bytes"]) == expected, name)
        if not expected[1]:
            require(row["write_attempts"] == 0, name)
        if name.startswith("hold_"):
            require([120, "HOLD", 0] in row["events"], name)
        records[name] = row
    return records


def race(n=100):
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(n):
            job = Trial("ordered", lambda: 0)
            for _, op in AB:
                job.change(op)
            barrier = threading.Barrier(2, timeout=5)

            def compete(op):
                barrier.wait()
                return job.step() if op == "write" else job.change("-B")

            order = ["write", "revoke"] if i % 2 else ["revoke", "write"]
            tasks = {op: pool.submit(compete, op) for op in order}
            values = {op: task.result() for op, task in tasks.items()}
            if values["write"] == "PART":
                job.pump()
            row = job.finish()
            before = next(offset for _, op, offset in row["events"] if op == "-B")
            require(before in (0, CHUNK) and row["bytes_written"] == before
                    and row["result"] == "DENY", row)
            require(row["write_attempts"] == before // CHUNK, row)
            rows.append(dict(trial=i+1, bytes_at_withdrawal=before,
                             received=row["receiver"]["bytes"], events=row["events"]))
    return rows


if __name__ == "__main__":
    print(json.dumps(dict(schedules=replay(), contention=race()), indent=2))
