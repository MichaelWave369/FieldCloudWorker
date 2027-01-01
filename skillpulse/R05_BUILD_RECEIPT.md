# Forge → Wayne handoff: R05 Sovereign Identity & Trust candidate 0.1

Owner: MichaelWave369. Controlling candidate spec:
[SOVEREIGN_IDENTITY_R05.md](SOVEREIGN_IDENTITY_R05.md), SHA-256
`7343b4424c2f92165f8dc4d735672f1935b5db3173663610f0de47069b9cb710`.
Base: main `60d1c2e560217d5e362434ed087c5db76d5646a4` (R04 GMED and
successful published observation). All 35 baseline Git blobs compare equal.
No existing code, data, workflow, permission or receipt altered.

| Candidate artifact | SHA-256 |
|---|---|
| worker/fleet_trust.py | 93ef03b89d37cd7d7991aa48bd12b02ee85b3434554e95062220a5871f28d32f |
| tests/test_fleet_trust.py | 4d7f942178999b18c6bf7600f14f3d98739f559c22ef75be9d51b08c07f3c29a |

## Implementation and verification

- ST-01: R04 preflight invoked first; tests reject stale and tampered receipts.
- ST-02: external key and current snapshot pins, time and issuance checks.
- ST-03: candidate and role exact match, distinct keys, revoked/absent HOLD.
- ST-04: libsodium detached Ed25519 verification of four domain-separated
  messages; strict non-small-order prime subgroup checks on keys and R points.
- ST-05: bounded parsing, local verification only, invariant five no-authority
  flags, no real trust-state mutation.
- ST-06: local verification executed; independent code/security review and
  actual owner security signoff remain outside Forge authority.

Runtime used: Python 3.12.16, Node v24.24.0, libsodium 1.0.18,
OpenSSL 3.5.10 (disposable fixture signer). No installations or Python
package updates. R05 requires a discoverable compatible libsodium shared
library, not a dependency of the original worker. Tests additionally use
OpenSSL; missing crypto prerequisites mean skipped tests, not proof.

Commands:
- `python -m unittest discover -s tests -p 'test_fleet_trust.py' -v`:
  15/15 passed, multiple negative variants, actual cross-library signatures.
- `python -m unittest discover -s tests -q`: 78/78 passed, including Node
  wrapper. Re-executed on latest main's exact 35 baseline blobs.

Preserved failure / implementation decision: the initial candidate used
OpenSSL verification and passed its first 14 tests. An additional local
adversarial probe found that the installed verifier accepted a degenerate
Ed25519 key/signature combination. This was a blocker, not accepted proof.
Replaced verifier with libsodium and documented prime-subgroup validation
for older releases, using its typed library primitives. Reproduced rejection
of degenerate and mixed-order points in the expanded suite. OpenSSL only
signs disposable test data now. No unsupported cryptographic algorithm
implemented. The changed runtime choice is deliberately disclosed;
independent security review must examine the native binding, pin model,
subgroup check, test coverage and missing-backend behavior.

## Limitations and human gate

No real owner key or repository enrollment; generated test keys only exist
in temporary tests. All signature claims are relative to externally trusted
anchors and reference clock. No independently verified GitHub identity,
key ownership, reviewer approval, claimed check execution, replay rejection,
monotonic snapshot custody or revocation distribution. No live trust route
or schedule. Actual trust anchors, storage and enrollment require separate
owner-approved policy. Do not merge this security-sensitive candidate on a
green unit-test result alone; obtain explicit owner security review/approval
of the exact candidate and any independent findings.

Requested Wayne autonomy: level 2, non-destructive independent checks.
Verify exact candidate hashes; run focused/full tests with crypto backend
present; challenge native binding length/type, signature/key validation,
scope, freshness, auth flags and baseline invariants; inspect CI logs for
any skipped crypto tests. Candidate prepared, no independent verification
or release claim made by Forge.
