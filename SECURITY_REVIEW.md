# Before the First Byte
### A proposed security test for queued model exports

**Prepared for Dario Amodei and the Anthropic security team**  
Rusty Williams McMurray · TQNM Lab · Soulshine · December 31, 2026

Dario,

How long can a revoked “yes” live in a queue? We tested one concrete case. Two people authorized an export, one withdrew a minute later, and the job ran a minute after that. **The receiver got zero bytes when the withdrawal and the write shared a single order. A worker trusting its queued approval sent the whole model.**

I propose a release test for any system that can move model weights. Once a withdrawal has been acknowledged, can a previously approved job still start sending? Run the same export with both approvals intact so that simply disabling exports cannot pass.

## What happened on the clock

| Scenario time | Elapsed seconds | Observation |
| --- | ---: | --- |
| 09:00 | 0.000033 | Both simulated votes were present. |
| 09:01 | 60.000266 | The gate recorded B’s withdrawal. |
| 09:02 | 120.002934 | The queued job attempted to start. |
| 09:02 | 120.002971 | The gate denied it. Zero payload writes were attempted. |
| End of stream | | A separate process read zero bytes. |

These are monotonic elapsed times from the recorded run. The 09:00 start is a scenario label. The protected object was a 1 MiB synthetic matrix. Both the cached-approval control with withdrawal and the still-authorized control received exactly 1,048,576 bytes with the same SHA-256 as the source. See the three receipts in `evidence/live.json`.

## What the gate guarantees within this model

One lock orders each approval change and each nonblocking write to a local pipe. The write requires A and B under that lock. If B’s withdrawal takes the lock first, B is absent when the writer checks. With no new approval, the write cannot proceed. If authority is known to be unavailable, the job waits and checks again on resumption. Each new chunk needs a current decision.

The measurement boundary is the sender’s successful OS pipe write. The child independently counts what eventually arrives. Bytes already accepted into a buffer can arrive after withdrawal. The gate cannot recall them.

## Where it failed and why that matters

| Test | Receiver observation |
| --- | --- |
| Checked at 119 seconds, withdrawn at 119.99, sent at 120 | The precheck let all 1,048,576 bytes through. The ordered check stopped all of them. |
| Authority explicitly unavailable | Zero bytes while held. After recovery a valid job completed and a revoked job stayed at zero. |
| Operator withdrew at 60, change reached the gate at 121 | The gate still believed both approvals were valid at 120. All 1,048,576 bytes passed. |
| Withdrawal after one successful chunk | The receiver retained 4,096 bytes. No further chunk was written. |

The archived suite includes 15 scripted schedules and 100 first-write races. In 50 races withdrawal won and zero bytes arrived. In 50 the write won and 4,096 bytes arrived. The harness permits one competing chunk, then tests continuation after withdrawal. It alternates thread submission order. **The split is a scheduling observation, not an estimate of risk or a bound on data loss in a running stream.**

## What I would ask an independent team to verify

1. Define exactly when a withdrawal is acknowledged and which boundary counts as release. Require zero newly accepted payload bytes after acknowledgment for that grant, including queued retries. Record the first write separately from eventual delivery.
2. Repeat with harmless synthetic weights across isolated workers, restarts, stale replicas and unavailable authority. Measure denied valid requests and delay as well as unauthorized bytes. Include a full, hash-matched authorized transfer.
3. Verify that every export route is subject to the same rule. Separate the authority, the enforcement point and the evidence collector. Bind approval to the exact object, destination and single operation. Challenge any path that can retain a usable approval after withdrawal.

Here the two approvers are labels in one trusted process. The receiver is a separate process on the same host. The experiment assumes cooperative code, exclusive use of the gate and accurate knowledge of availability. It does not test stolen credentials, compromised hosts, alternate channels, crash recovery, real networks or distributed revocation. It establishes a local regression test for one failure mode. Broader theft resistance remains untested.

**Reproduce** with `python3 -EBs verify.py --live` on Linux from the package root. See README.md for the method, LICENSE for Business Source License 1.1 terms and NOTICE for attribution.

Copyright © 2026 Soulshine. Research direction by Rusty Williams McMurray. Prepared with ChatGPT for independent review.
