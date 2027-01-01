# SkillPulse369 R06 — Key Ceremony and Revocation Ledger

**Offline candidate v0.2 (owner/genesis-bound wire)**; depends on R05 (PR #8) and R04. Human-directed
scope: advance key custody and revocation without real keys or enrollment.
This is a bounded ledger verifier, not a key generator, signer, custody
service, enrollment service, trusted clock, or production trust policy.

## Trust boundary

The caller obtains the raw 32-byte owner public key, SHA-256 of that key,
**current ledger-head block SHA-256** and current UTC time via independent
trusted channels. No anchors come from the untrusted ledger. The owner key
is a claim about custody, not proved GitHub identity. A matching chain
establishes consistency and signatures relative to those anchors, not
that they were honestly distributed. A previously trusted but stale head
can still be replayed if the caller uses an old external pin. An extracted
pre-revocation R05 snapshot plus owner signature is still independently
R05-usable with the former source/reviewer keys and a stale snapshot pin
until that snapshot expires (at most 30 days from its asserted issuance),
subject to R04/R05 freshness checks. Revocation is not instant or enforced
globally; the current pin must be replaced via a trusted custody channel.
Event/snapshot times are owner-asserted, not independently timestamped;
monotonicity and the supplied clock do not prevent owner backdating. State
persistence, secure head distribution and atomic anti-rollback storage are
not implemented. No real owner keys, source keys or candidate registry
updates are authorized. No private keys accepted by the verifier.

## Wire format

A bounded local UTF-8 JSONL file has exactly 1–32 blocks, each of three
single-line JSON objects in this order, all nonempty, each 1–4096 bytes.
LF is the only line delimiter; final LF required, no raw CR, no blank lines.
Maximum input 32 × 3 × 4097 bytes. Byte-exact hashes and signatures cover
the JSON line bytes, without LF. Each block hash is SHA-256 of
`snapshot_line + LF + event_line + LF + seal_line` (no final LF).
All objects use R04 strict parsing (no duplicate keys, numeric tokens,
unknown fields, or deeply nested structures); no embedded file paths,
URLs, arbitrary payloads or instructions. The trusted current head pin
matches the final block hash exactly.

### Snapshot line

Unchanged R05 `skillpulse.trust-snapshot.v0.1`: snapshot_id, issued_at,
expires_at, authority (none), entries (unique R04 candidates, matching
roles, EVIDENCE_KEY_ACTIVE or REVOKED, distinct validated source/reviewer
keys, not owner key). Snapshot_id is the decimal string of block index
starting at one. Issued_at equals event_at. Every snapshot has a positive
lifetime of at most 30 days. Only the final snapshot must be active at the
evaluation time; prior snapshots may expire or overlap. No future event.
Successive issuance times are strictly increasing. The current snapshot
remains compatible with R05.

### Event line — skillpulse.key-ceremony-event.v0.2

Fields (exact): schema, sequence (decimal string of 1-based block index),
previous_block_sha256 (64 lowercase hex, all zero for genesis; otherwise
exact preceding block digest), snapshot_sha256 (SHA-256 of snapshot line),
owner_key_sha256 (must exactly match the externally pinned raw owner key
digest), ledger_id (must exactly match the ID independently recomputed
from that owner digest and the exact genesis snapshot bytes), event_at (canonical UTC timestamp), action (ADD/ROTATE/REVOKE/RENEW),
repository (exact R04 candidate or literal none for RENEW).

Compute the constant lowercase ledger ID for all events as:

```
SHA256(b"SkillPulse369/R06/ledger-id/v0.2\x00"
       + RAW32(owner_key_sha256)
       + RAW32(SHA256(genesis_snapshot_line)))
```

RAW32 decodes the 64 lowercase hexadecimal digest to its exact 32 bytes.
The external head pin transitively binds it and the owner digest through
every event and predecessor hash. Every ADD/ROTATE proof signs those
exact owner- and genesis-bound event bytes. A second owner cannot reuse
proofs signed for the first owner by re-signing the owner event/snapshot;
changing those two fields also changes the proof message. Different
genesis snapshot bytes produce different IDs for the same owner. Identical
owner and genesis snapshot bytes deliberately identify the same ledger
namespace; divergent valid histories still require a genuinely current
external head pin. This is not durable fork detection or identity proof.
No silent v0.1 fallback: the pre-freeze event/seal format is rejected.

### Seal line — skillpulse.key-ceremony-seal.v0.2

Fields (exact): schema, owner_event_signature, snapshot_signature,
source_proof, reviewer_proof. Signature is 128 lowercase hex (64 raw bytes).
Owner signs event bytes; owner also signs snapshot bytes under existing
R05 snapshot label. For ADD/ROTATE the two newly introduced keys sign
the **same event bytes** under different proof labels. For REVOKE/RENEW
both proofs must equal the literal string none. Domain construction reuses
the R05 Ed25519 primitive:
`b"SkillPulse369/R05\x00" + ASCII label + b"\x00" + raw_line`.
The labels are `snapshot`, `r06-v02-owner-event`, `r06-v02-source-proof`,
`r06-v02-reviewer-proof`. New event/PoP labels are disjoint from v0.1 and
R05 offer/receipt/review labels; the unchanged R05 snapshot label keeps
snapshot compatibility deliberately. The event binds exact snapshot,
sequence, predecessor, owner digest and ledger ID. R05 strict point/subgroup
verification is reused, with an explicit R06 pre-check that the Ed25519 S
scalar (last 32 signature bytes, little endian) is less than the group
order, before calling the existing libsodium verifier.

## Transition rules

| Action | Rule |
|---|---|
| ADD | Genesis must be ADD of one active candidate. Later ADD inserts exactly one previously absent candidate as active; all existing entries equal. Both new keys prove possession. |
| ROTATE | One existing active repository changes both keys, remains active, and keeps role. All other entries equal. Both new keys prove possession. Owner-signed replacement does not require old-key consent (recovery boundary). |
| REVOKE | One active entry becomes REVOKED; role and keys unchanged; all other rows equal. Both proof fields none. |
| RENEW | Exact registries equal; repository none; only metadata/time and chain advance. Both proof fields none. |

No row removal, revoked-to-active transition, key reuse anywhere in history
(including old source/reviewer roles, revoked keys or owner key), multiple
row changes or owner rotation. A revoked candidate cannot be re-enrolled
within this chain. The verifier checks every snapshot, including inactive
ones, all points, all applicable signatures and transition invariants.
The 32-block limit is deliberate; an extension/checkpoint migration
requires a separate reviewed policy.

## Output and human gate

`REVIEW_ONLY / LEDGER_HEAD_MATCHED` (exit 0) means supplied current
head pin and all bounded chain checks matched. The v0.2 result returns
ledger ID, head and current snapshot digests, exact snapshot_id, active/revoked counts and reference
time, and actual libsodium backend version. `HOLD` (exit 1) returns static
reason only, no partial proof. Unexpected Python errors and malformed CLI
arguments (including abbreviated or repeated options) return static HOLD
without echoing inputs. Conventional `--help` is informational, exit 0
without a verification receipt. A native crash,
termination or missing/malformed output still means HOLD for consumers;
never treat exit 0 alone (including help) as approval.
Every output has authority_granted, enrollment_granted, source_verified,
review_verified and check_claims_verified false. Signature/ledger match
does not authorize R05 trust anchors, real keys or check execution. R06
does not call the existing runtime or schedule. No persistent writes,
network, data-supplied commands or private key material processing.
Uses the landed R05 optional libsodium runtime (stable >= 1.0.18);
disposable OpenSSL signer in tests only. The version floor checks API
compatibility, not package authenticity. By default the trusted OS, loader
and runtime environment are assumed. The operator may provide both
`--libsodium-path` (absolute trusted local path) and
`--libsodium-sha256` (independently obtained lowercase digest); R05 checks
the bounded regular file before loading. Neither is ledger-controlled,
and neither protects against a hostile loader, transitive dependency or
file replacement between hashing and loading. Missing/incompatible
crypto backend or invalid pin fails closed. Hosted pull-request runs
cannot skip the R06 crypto class; missing prerequisites fail the gate and
the actual supported version is printed as `R06_CRYPTO_PROOF`. Skipped
crypto fixture tests outside PR context never count as tested. The Linux
hosted PR suite also verifies a real signed disposable fixture through
the actual loaded libsodium file with its explicit path and SHA-256 pin;
non-Linux local runs report that platform-specific test as skipped.

Requirements: KC-01 bounded strict wire and external anchors; KC-02 complete
hash links, monotonic sequence/time and head freshness; KC-03 authorized
transition semantics and historical key-reuse rejection; KC-04 source and
reviewer PoP + two owner signatures with owner/genesis binding and domain separation; KC-05 no
authority/secret/live effects; KC-06 fixture-based regression and independent
review. Actual key ceremony, owner root transition, trusted anchor delivery,
append-only durable storage, compare-and-swap custody, network and fleet
admission are deferred. R05 is landed; R06 remains a separate offline
candidate requiring exact-head independent code/security review, hosted
non-skipped proof and explicit owner security approval before merge.
