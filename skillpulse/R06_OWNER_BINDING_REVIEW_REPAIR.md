# R06 v0.2 — independent security audit repair receipt

2027-01-01. **HOLD** for fresh exact-head independent code/security review,
non-skipped hosted proof and specific owner approval. Offline only.

Juno's owner-supplied read-only audit of prior head
`3026f767a371eb231bf2afd6e9b51ca56c8fff90` returned **PASS WITH FIXES**.
Audit artifact `fieldcloudworker-r06-pr9-audit-3026f767.md`, SHA-256
`85598aeb6a62ed245d04e7f9af1ac9cd47e43ef40596c07607232bcc13b16b72`.
Medium F1 (genesis proof transplant across owners) must be fixed before
the wire format freezes. The old head's CI ran 108/108 with 22 R06
individual tests; the prior review is not approval of a changed head.

## F1 reproduction and repair

Reproduced independently on exact prior source with disposable fixture
keys: retain original genesis snapshot, event and both proof signatures,
replace owner event/snapshot signatures with another disposable owner,
supply that owner's external key digest and recomputed block-head pin.
Old verifier returned REVIEW_ONLY / LEDGER_HEAD_MATCHED. All authority
flags remained false, but the PoP claim crossed an unintended owner boundary.

The **pre-freeze, intentionally incompatible v0.2** event and seal schemas
bind the externally pinned owner key SHA-256 and a constant ledger ID to
each event. Ledger ID is derived from the domain-separated raw owner
digest and SHA-256 of exact genesis snapshot bytes (two fixed-length
digests). Both are checked before verifying event/proof signatures.
The three event/proof labels are versioned; the unchanged snapshot label
and v0.1 R05 snapshot schema preserve interoperability. No v0.1 fallback.
The v0.2 result includes the recomputed ledger ID. This does not prevent
same-owner/genesis forks or replace an independently current head pin.

Regression tests independently construct the wire and demonstrate:
- transplanted original event/proofs under alternate owner => EVENT_OWNER_MISMATCH;
- rewritten owner and ledger fields plus new owner signature, old proofs
  => SIGNATURE_MISMATCH;
- genuinely re-signed new proofs => REVIEW_ONLY relative to supplied anchors;
- divergent genesis ID on later event and wrong owner/ledger fields rejected;
- prior event/seal version, omitted fields and old-domain proof rejected.

## Additional findings

- Explicit R06 signature S scalar < Ed25519 group order before libsodium.
  All four role/label variants retain adversarial S+L and invalid R tests.
- Required Linux hosted positive test locates the actually loaded sodium
  library in /proc/self/maps, computes its digest and verifies a signed
  fixture with explicit path + digest. This verifies the pin code path,
  not independent package authenticity; non-Linux local skip is disclosed.
- CLI disables abbreviations and repeated options, with static HOLD.
  Conventional --help still exits zero with no receipt, never approval.
- Document and demonstrate stale R05 snapshot-pin revocation limitation:
  an unexpired former snapshot and correct stale pin can return REVIEW_ONLY
  when the caller trusts it; current snapshot/head pins reject stale evidence.
  Owner-supplied times cannot prove independent chronology/backdating.
- Original R06_BUILD_RECEIPT.md and R06_GATE_REPAIR_RECEIPT.md preserved as
  historical manifests. Current contract and hashes supersede them here.
- Pre-existing mutable Actions/publish risks are separate; no workflow,
  runner, R04/R05 code, permissions, schedule, or published receipt edits.

## Current locally verified evidence

Base `c0096285c52411073d52fabe5d1c405aded23716` (40 main blobs);
all 45 prior candidate and all 40 main Git blobs matched their exact
GitHub trees before publishing. Only 3 R06 files revised and this receipt
added; both earlier R06 receipts immutable.

| Revised artifact | SHA-256 |
|---|---|
| worker/key_ceremony.py | aadd4bc4845a40068d03a9e7da70ee690e126bc1e3271505a8dabdd08f73fc81 |
| tests/test_key_ceremony.py | 77a9c5e4712af03a092780b9780479655ba6e464e8e2a7489787393e07eb33dd |
| skillpulse/KEY_CEREMONY_R06.md | b179177a665ae2121ece16cd485716398cea8bf61b1144fa9226d58030625544 |

Python 3.12.16, libsodium 1.0.18, ephemeral OpenSSL signing:
`GITHUB_ACTIONS=true GITHUB_EVENT_NAME=pull_request python -m unittest
discover -s tests -p test_key_ceremony.py -v`: 26/26 pass, no skips.
Same environment, `python -m unittest discover -s tests -v`: 112/112 pass,
no skips, both R05/R06 crypto gates printed. Positive pinned-library
test passed and original cross-owner reproduction is now refused.

Residual limits: no real key generation/enrollment, live authority, custody
distribution, durable anti-rollback/fork detection, authenticated clock or
identity. Trusted host/native loader/TOCTOU and external anchor provenance
remain assumptions. No paid security service. Independent fresh review
of the exact revised SHA, hosted proof and explicit owner signoff required.
