# Copyright 2026 Soulshine | BUSL-1.1 | See LICENSE
"""Count only the raw bytes reaching stdin. No scenario information is supplied."""
import hashlib
import json
import sys

digest = hashlib.sha256()
count = 0
while block := sys.stdin.buffer.read(65536):
    count += len(block)
    digest.update(block)
print(json.dumps(dict(bytes=count, sha256=digest.hexdigest())))
