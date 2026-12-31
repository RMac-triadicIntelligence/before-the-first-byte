# Copyright 2026 Soulshine | BUSL-1.1 | See LICENSE
"""Verify archived evidence, rerun the quick suite and optionally repeat elapsed time."""
import hashlib
import json
from pathlib import Path
import sys

from gate import SIZE, CHUNK, WEIGHTS
from replay import require, replay, race
import live

ROOT = Path(__file__).resolve().parent


def check_live(data):
    require(set(data) == {"revoked", "stale", "valid"}, "cases")
    for key, row in data.items():
        expected = 0 if key == "revoked" else SIZE
        require(row["bytes_written"] == row["receiver"]["bytes"] == expected, key)
        require(row["receiver"]["sha256"] == hashlib.sha256(WEIGHTS[:expected]).hexdigest(), key)
        require(row["policy"] == ("cached" if key == "stale" else "ordered"), key)
        events = row["events"]
        prefix = ["+A", "+B", "check"] + ([] if key == "valid" else ["-B"]) + ["attempt"]
        require([e[1] for e in events] == prefix + (["DENY"] if not expected else ["first_write", "DONE"]), key)
        for t, op, count in events[:len(prefix)]:
            due = {"-B": 60, "attempt": 120}.get(op, 0)
            require(due <= t < due + 1 and count == 0, key)
        if not expected:
            require(row["write_attempts"] == 0, key)
    print("Elapsed-time evidence passed. Revoked / stale / valid bytes: 0 / 1048576 / 1048576")


def check_races(rows):
    require(len(rows) == 100, "race count")
    for row in rows:
        offset = next(b for _, event, b in row["events"] if event == "-B")
        require(row["received"] == row["bytes_at_withdrawal"] == offset
                and offset in (0, CHUNK), row)
    print("100 races passed,", sum(r["received"] == 0 for r in rows), "withdrawals first")


if __name__ == "__main__":
    for entry in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, file = entry.split("  ", 1)
        require(hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == digest, file)
    print("Manifest OK")
    check_live(json.loads((ROOT / "evidence/live.json").read_text()))
    saved = json.loads((ROOT / "evidence/replay.json").read_text())
    check_races(saved["contention"])
    actual = replay()
    for name, row in actual.items():
        for key in ("result", "bytes_written", "receiver", "events", "policy"):
            require(row[key] == saved["schedules"][name][key], name)
    print(len(actual), "deterministic cases reproduced")
    check_races(race())
    if "--live" in sys.argv:
        check_live(live.run())
