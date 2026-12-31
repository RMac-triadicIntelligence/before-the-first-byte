# Before the First Byte

**Can a queued model export outlive the permission that authorized it?**

Two people approve at 09:00. One withdraws at 09:01. The job wakes up at 09:02. In our local experiment the cached approval let the entire synthetic model through. When withdrawal and the first write shared one lock, the receiver counted **zero bytes**. The authorized control delivered every byte.

[Read the security brief](SECURITY_REVIEW.md) · [Inspect the elapsed-time receipts](evidence/live.json) · [Review the schedules and races](evidence/replay.json)

## The two-minute experiment

| Run | Approvals at execution | Decision rule | Payload bytes received |
| --- | --- | --- | ---: |
| Withdrawal recorded | A only | Check at each write | 0 |
| Same withdrawal | A only | Trust queued approval | 1,048,576 |
| Still approved | A and B | Check at each write | 1,048,576 |

The time of day is illustrative. The minute intervals elapsed in real time. Three distinct child processes read raw payloads through local OS pipes. The three jobs start in sequence within the same second. Each child reports its count and SHA-256 after EOF. It knows nothing about the test case. All weights are generated locally. No network, external account, customer data or model files are used.

**Important failure.** When the operator withdrew but the gate did not receive the change until after the transfer, the receiver got all 1,048,576 bytes. A local check is only as current as the authority it reads.

## Reproduce

Use Linux, CPython 3.10 or later, standard library only, and a pipe with PIPE_BUF of at least 4,096 bytes. Tested on CPython 3.12.16. From the extracted project directory run

```sh
sha256sum -c SHA256SUMS
python3 -EBs verify.py
python3 -EBs verify.py --live
```

The first Python command checks saved receipts and reruns 15 deterministic schedules and 100 two-thread races. The second also waits two minutes to repeat the three timed trials. A failure exits nonzero. To print fresh JSON to stdout, run `python3 -EBs live.py` or `python3 -EBs replay.py`. No command rewrites the archived evidence. The manifest detects changes relative to this copy. It is unsigned.

## Reading the evidence

- [gate.py](gate.py) creates a 512 × 512 little-endian float32 matrix and one private pipe per trial. Its ordered rule requires two distinct simulated votes. The lock protects changes and each nonblocking OS write. A full pipe releases the lock and forces a fresh check on retry.
- [receiver.py](receiver.py) reads until EOF and hashes raw bytes, including the empty stream. The parent compares the count and digest with the exact prefix of the source. No protocol header goes down the payload pipe.
- [live.py](live.py) uses elapsed monotonic time, with a one-second tolerance for starting scheduled actions. [replay.py](replay.py) uses logical time for scripted cases and a barrier for the races. The two cached policies use the same snapshot code. The precheck control refreshes that snapshot close to execution.
- Event tuples are [seconds, event, cumulative bytes accepted by the pipe]. +A and +B grant, -A and -B withdraw. The event list gives the order when times tie. Race times are placeholders set to zero. Only the event order matters there. The first_write marker follows acceptance of the first 4,096 bytes. Write attempts include would-block retries, so counts can vary.
- [verify.py](verify.py) compares reproducible outcomes and checks race invariants. Exact timestamps, retry counts and race splits can vary. A successful race means bytes at withdrawal equal final bytes received, even when a write wins.

## Scope and ownership

This is a new, standalone demonstration of the GRACE permission-at-execution principle. It does not use the private kernel, a real identity provider, an actual model or a production export service. It does not reproduce the earlier 4,840-schedule study. See [security assumptions and follow-up](SECURITY_REVIEW.md).

Research direction and original question by Rusty Williams McMurray, TQNM Lab. Experimental implementation and analysis with ChatGPT. No affiliation with or endorsement by Anthropic is implied.

Copyright © 2026 Soulshine. [Business Source License 1.1](LICENSE), version 1.0.0. No Additional Use Grant. Change Date 2030-09-02. Change License Apache License 2.0. See [NOTICE](NOTICE).
