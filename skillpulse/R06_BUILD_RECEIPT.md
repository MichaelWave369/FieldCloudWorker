# Forge → Wayne handoff: R06 key ceremony candidate 0.1

Owner MichaelWave369. Controlling spec [KEY_CEREMONY_R06.md](KEY_CEREMONY_R06.md)
SHA-256 `79f86f90b105e3ac6fcddb24bcc8fac7088a8cf0c30be32dab210683329e9c74`.
Dependency/base: R05 candidate PR #8 head
`42806e81157d31e61a2dc9a5f552d6cfb5c679a1`. All 39 baseline Git blobs
verified unchanged. This depends on R05, not current main; no implicit
permission to merge the stacked branch into R05 or bypass R05 review.

| New artifact | SHA-256 |
|---|---|
| worker/key_ceremony.py | 0938fbf7b3eaec0909e66eb2a37985715ea46123f28926bbd11d49ad5cfd4131 |
| tests/test_key_ceremony.py | b3512709d2beef5cd738e2e2d57167e420357745dd7b446e3c7d99d047203779 |

## Requirement coverage and evidence

- KC-01: strict three-line blocks / R04 JSON bounds: framing, limits,
  duplicate keys, bad bytes, owner and head pin tests.
- KC-02: monotonic index/time, exact predecessor hashes, head lifetime:
  broken link, repeated sequence, stale/early timing, truncation tests.
- KC-03: ADD/ROTATE/REVOKE/RENEW, historic key reuse prevention, no
  resurrection or deletion: positive five-block and adversarial tests.
- KC-04: four signature types, domain separation, strict points and
  possession of both newly introduced keys: wrong keys, wrong domain,
  tampered signatures/points and prohibited extra proof tests.
- KC-05: invariant no-authority outputs, local bounded read, no production
  artifacts or private keys in repository, no network or persistent writes.
- KC-06: local combined proof against exact R05 candidate. Verified final
  snapshot digest enables signed R05 evidence for active synthetic PhiBot
  and refuses revoked synthetic FieldDeck. No actual repository participated.

Runtime Python 3.12.16, local libsodium and OpenSSL (test signer only);
no dependency or workflow modifications. Test keypairs are ephemeral;
no actual trust anchors in code, fixtures or logs.

Commands:
- `python -m unittest discover -s tests -p 'test_key_ceremony.py' -v`:
  15/15 passed; actual crypto, multiple negative variants.
- `python -m unittest discover -s tests -q`: 93/93 passed; no skips,
  including existing R05 crypto and R03 Node wrapper.

## Decisions and limitations

Bounded, offline full-chain validation (32 blocks), not mutable custody
or replay state. Pins and the clock must be truly current and independently
trusted; stale external pin can permit replay. No owner root rotation,
revocation distribution, storage, actual enrollment or authority. Owner
recovery can rotate an active entry without old-key consent, given two
new-key proofs and valid owner signatures; no revoked entry can return
within a chain. This is a proposed policy requiring review, not a real
grant. Skipped crypto tests never establish proof.

Requested Wayne autonomy Level 2: independently verify exact hashes,
full tests, chain transition and malformed-input boundaries, public point
validation reuse, current anchor and clock trust model, and R05 snapshot
interoperability. Retarget to main only after R05 lands; then run hosted
CI on the current merge candidate and obtain independent security and
owner review. No existing worker, schedule, permissions or production
trust state changed. Candidate prepared, no release claim.
