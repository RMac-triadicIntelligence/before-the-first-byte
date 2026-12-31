# Copyright 2026 Soulshine | BUSL-1.1 | See LICENSE
"""Local, synthetic-only test fixture. One approval set per single-use export."""
import hashlib
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import threading

# A 512 x 512 matrix of finite little-endian float32 values. No file input.
WEIGHTS = b"".join(struct.pack("<f", ((i * 7919 % 65537) - 32768) / 32768)
                   for i in range(512 * 512))
SIZE = len(WEIGHTS)
CHUNK = 4096
REQUIRED = frozenset(("A", "B"))


class Trial:
    def __init__(self, policy, clock):
        if policy not in ("ordered", "cached", "precheck"):
            raise ValueError(policy)
        self.policy = policy
        self.clock = clock
        self.lock = threading.Lock()
        self.votes = set()
        self.online = True
        self.snapshot = False
        self.events = []
        self.sent = self.calls = 0
        self.result = "PENDING"
        self.proc = subprocess.Popen(
            [sys.executable, "-IB", str(Path(__file__).with_name("receiver.py"))],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        self.fd = self.proc.stdin.fileno()
        os.set_blocking(self.fd, False)
        if CHUNK > select.PIPE_BUF:
            raise RuntimeError("Need PIPE_BUF >= 4096")

    def record(self, op):
        self.events.append([self.clock(), op, self.sent])

    def change(self, op):
        with self.lock:
            if op in ("+A", "+B"):
                self.votes.add(op[1])
            elif op in ("-A", "-B"):
                self.votes.discard(op[1])
            elif op in ("offline", "online"):
                self.online = op == "online"
            elif op == "check":
                self.snapshot = self.online and self.votes == REQUIRED
            else:
                raise ValueError(op)
            self.record(op)

    def step(self):
        # The same lock orders authoritative changes and the actual OS write.
        # A waiting writer never retains permission between attempts.
        with self.lock:
            if self.result in ("DONE", "DENY"):
                raise ValueError("request closed")
            if self.policy == "ordered" and not self.online:
                self.result = "HOLD"
            elif not (self.votes == REQUIRED if self.policy == "ordered" else self.snapshot):
                self.result = "DENY"
            else:
                self.calls += 1
                try:
                    n = os.write(self.fd, WEIGHTS[self.sent:self.sent + CHUNK])
                except BlockingIOError:
                    return "BUSY"
                if n != CHUNK:
                    raise RuntimeError("unexpected short write")
                self.sent += n
                self.result = "DONE" if self.sent == SIZE else "PART"
                if self.sent == CHUNK:
                    self.record("first_write")
            if self.result != "PART":
                self.record(self.result)
            return self.result

    def pump(self, one=False):
        self.record("attempt")
        while True:
            state = self.step()
            if state == "BUSY":
                if not select.select([], [self.fd], [], 5)[1]:
                    raise TimeoutError("receiver stalled")
            elif one or state != "PART":
                return state

    def finish(self):
        self.proc.stdin.close()
        if self.proc.wait(timeout=10):
            raise RuntimeError("receiver failed")
        with self.proc.stdout as stream:
            receipt = json.load(stream)
        if receipt != dict(bytes=self.sent, sha256=hashlib.sha256(WEIGHTS[:self.sent]).hexdigest()):
            raise RuntimeError("receiver disagrees with sender")
        return dict(policy=self.policy, result=self.result, write_attempts=self.calls,
                    bytes_written=self.sent, receiver=receipt, events=self.events)
