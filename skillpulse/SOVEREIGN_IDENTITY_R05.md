# SkillPulse369 R05 — Sovereign Identity & Trust (offline evidence candidate)

Version **0.1 / candidate**. Builds on R04 voluntary evidence preflight. The
owner requested the next milestone and bounded auto-GMED. This milestone is
security-sensitive: it changes the proposed trust model, not live
permissions. **No production keys, approvals, enrollment, repository writes,
network collection, scheduling or changes to the R03/R04 execution paths.**
Final security/owner signoff is separate from a successful fixture.

## Threat and authority model

R04 checks schemas and exact byte correlation but cannot authenticate a pin.
R05 adds four Ed25519 signature verifications under explicitly pinned public
keys. The verifier receives a candidate trust snapshot and an external
owner public key (32 raw bytes, lowercase hex). The operator must obtain
**both** SHA-256 pins for the raw owner key and current snapshot through a
trusted independent channel, not from the untrusted candidate bundle. The
clock is also caller-supplied trusted UTC. Without a genuine trust anchor
the result is only a self-consistent cryptographic simulation. Key possession
does not independently prove GitHub ownership, human identity, execution,
or approval by MichaelWave369. No actual owner key is included.

A snapshot is signed by the pinned owner key. A candidate's source key signs
its offer and receipt separately; a different reviewer key signs the review
pin. Key reuse across any source, reviewer, and owner role is prohibited.
The same snapshot may contain 1–4 R04 registered candidates and explicit
active/revoked evidence-key statuses. Revocation of a key in the current
externally pinned snapshot causes HOLD. A stale-but-valid signed old snapshot
cannot be excluded by the verifier without the external **current** snapshot
pin, a trustworthy clock and external monotonic custody. No replay protection
or durable state is claimed. No automatic signer/key creation at runtime.

## Strict wire contract

The R04 three files, parsing/size limits and freshness constraints are
unchanged. Add exactly two input JSON objects, each 1–4096 bytes UTF-8,
no duplicate keys, numeric tokens, unknown fields or nested structures
deeper than 12. All strings below are validated. No embedded paths, URLs
or commands.

### Snapshot `skillpulse.trust-snapshot.v0.1`

- `schema`: exact schema above.
- `snapshot_id`: positive 1–10 digit string, a claimed version, not a
  verified monotonic counter.
- `issued_at`, `expires_at`: canonical UTC strings (R04 parser);
  issued < expiry, maximum 30 days, active at evaluation time.
- `authority`: literal `none`.
- `entries`: unique subset of the R04 candidate allowlist, 1–4 entries.
  Each has exactly `repository`, `role`, `state`,
  `source_public_key`, `review_public_key`. Roles match R04;
  state is `EVIDENCE_KEY_ACTIVE` or `REVOKED`. Public keys are
  64 lowercase hex characters (32 raw octets); distinct across all entries
  and owner. These statuses are only a testable policy representation,
  not enrollment or a new grant.

### Signatures `skillpulse.trust-signatures.v0.1`

- `schema`: exact schema above.
- `snapshot_signature`, `offer_signature`, `receipt_signature`,
  `review_pin_signature`: exactly 128 lowercase hex characters each
  (64 raw Ed25519 signature bytes).

For a raw file payload P, sign the exact bytes
`b"SkillPulse369/R05\x00" + ASCII label + b"\x00" + P`.
Labels are respectively `snapshot`, `offer`, `receipt`, `review-pin`.
No canonical reserialization; all original whitespace is covered.

## Execution boundary

A separate offline CLI requires the three R04 file paths, snapshot file,
signatures file, explicit owner public key, owner key SHA-256 pin, current
snapshot SHA-256 pin and UTC reference time. First enforce R04 preflight;
reject any non-PASS claim, stale or inconsistent input. Validate pins,
snapshot/key scope, active time window and source offer issuance no earlier
than snapshot issuance; then verify all four signatures. Use the installed libsodium C API for Ed25519; no custom signature
arithmetic. OpenSSL is used **only** as an independent test signer with
disposable keys in temporary directories. The verifier validates each key
and each signature R point, including the explicit prime-subgroup check
recommended in libsodium's documentation for older releases. It binds
only fixed library functions with typed buffers and never loads a
data-supplied library name. All five inputs are bounded; no verifier
private keys, direct subprocess, shell, network, or persistent writes.
A missing, incompatible or older-than-1.0.18 libsodium fails closed.
The version floor is an API compatibility check, not a security certification
or package authenticity check. The subgroup checks remain in place. By
default the trusted local OS, system library discovery/loader and runtime
environment are assumed. For a stronger operator-controlled check, pass
both `--libsodium-path` (absolute path) and `--libsodium-sha256` (trusted
lowercase SHA-256). The resolved regular library file (maximum 64 MiB) is
hashed before loading; partial or mismatched pins fail closed. Neither
option comes from evidence JSON. This is not protection against a hostile
host, loader environment, transitive dependencies or replacement of the
library between hashing and loading; use a trusted immutable installation
and independently obtained digest. No new Python package or workflow change;
libsodium is an optional R05-only runtime prerequisite. The original worker
never invokes the verifier. Tests additionally require OpenSSL with Ed25519
signing support. In GitHub Actions pull-request runs, the unskipped
dependency gate fails if either tool is missing, and the crypto test class
cannot skip. The log identifies the actual supported libsodium version
(`R05_CRYPTO_PROOF`). Other environments may explicitly skip absent
prerequisites; skipped crypto proof is not release evidence.

References: [libsodium signatures](https://doc.libsodium.org/doc/classical_cryptography/public-key_signatures)
and [point validation, including older-release subgroup compatibility](https://doc.libsodium.org/doc/classical_cryptography/point-arithmetic).

- `REVIEW_ONLY / SIGNATURE_CHAIN_MATCHED` (exit 0): four signatures,
  independent-pins consistency, R04 preflight and snapshot scope match
  relative to supplied anchors and clock.
- `HOLD` (exit 1): static reason, no rejected bytes or backend errors
  echoed. A failure never returns a partially verified chain. Invalid CLI
  arguments and unexpected Python exceptions get static HOLD receipts.
  A native crash, termination, or inability to emit stdout may prevent any
  receipt: consumers must treat absent/malformed output or nonzero exit as
  HOLD, never use an exit code alone as authorization.
- All outcomes keep R04 authority/enrollment/source-identity/reviewer-
  identity/check-execution flags false. New flag `signature_chain_verified`
  true only on full verification, not proof of trust-anchor provenance.

## Fixture proof

```sh
python -m unittest discover -s tests -p 'test_fleet_trust.py' -v
```

The tests create four disposable signing keypairs in temporary directories;
they sign the existing fictional R04 offer/receipt/review pin, build a
synthetic owner snapshot, and verify the signatures using libsodium. No
private or public trust anchor is committed. The test suite explicitly
challenges malformed, small-order and mixed-order points, signatures
under the wrong key or domain, re-pinned tampering, revocation, expiry,
and unavailable cryptography; audit regressions cover S+L noncanonical
signature scalars, invalid owner/reviewer/R points, static CLI rejection,
unexpected exceptions, version/library pins and reserved authority fields.
No actual candidate repository participates.

## Requirements / release gates

| ID | Requirement |
|---|---|
| ST-01 | Maintain R04 preflight, reject invalid/stale/non-PASS evidence |
| ST-02 | Explicit external owner-key and current snapshot pins, active window |
| ST-03 | Exact registered role, active key and distinct key custody |
| ST-04 | Four domain-separated Ed25519 signature checks under scoped, validated prime-subgroup public keys |
| ST-05 | Fail closed, bounded local data/process, no authority or runtime enrollment |
| ST-06 | Independent review and fixture-based reproducibility; baseline unchanged |

Deferred: authenticated distribution of actual owner anchor/current snapshot,
human key ownership ceremony, secure key storage, real revocation publication,
anti-rollback/replay ledger, GitHub provenance binding, fleet collection and
actual authorization. A current externally pinned snapshot and trusted keys
are **not supplied by this repository**. A successful synthetic test cannot
authorize a real key, reviewer or repository.
