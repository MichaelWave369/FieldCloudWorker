# R06 GMED preparation — main-base synchronization and defensive repair

2027-01-01; **offline candidate, HOLD pending fresh independent security
review, non-skipped hosted CI and exact-SHA owner review/approval**.

R05 #8 has landed at merge commit
`0e782da9539094fb1abe80a081570edb3d19cc65`, with the exact audited R05 tree.
Main advanced via ordinary observation receipt commit
`c0096285c52411073d52fabe5d1c405aded23716`. The earlier R06 draft head
`81d3ba7a5f7abb4eea7ca9737805205ffe2f6779` had four R06-specific files;
all 44 baseline/draft Git blobs matched that head before repair. The
current base's 40 blobs were then verified locally, incorporating the
three updated observation receipt blobs from main without modification.
R06_BUILD_RECEIPT.md is historical, not the revised artifact manifest.

The R05 external review findings are used as a preventive checklist,
not claimed as an independent R06 audit. Changes limited to R06:
- Result schema and five authority flags take precedence over extra fields.
- Unexpected Python exceptions and malformed CLI arguments produce static
  HOLD, without input detail. Missing/native-crash output is never approval.
- Optional paired operator library path + trusted SHA-256 pin uses landed
  R05's bounded file hash and version gate; no library choice from ledger.
- Required R06 PR-context dependency gate and unskippable crypto class.
- New adversarial fixtures: noncanonical S+L and degenerate R for each
  signature role, weak owner/reviewer points, historical cross-role reuse,
  32-block success and 33-block refusal, pinned library failure paths,
  unexpected Python failure and static CLI HOLD.

No R04/R05 code, workflows, permissions, schedules, observation receipts,
wire schemas or policies changed by this candidate. Existing signed-ledger
transition rules remain intact.

| Revised artifact | SHA-256 |
|---|---|
| worker/key_ceremony.py | d730c7e5e72e221cff2c12a29bc4e42dee645b3fe83a535618eb97b108c26915 |
| tests/test_key_ceremony.py | 6c69687b189ea8a3997819f905964f2a0fe21c2005f55291bb502351fdb376c6 |
| skillpulse/KEY_CEREMONY_R06.md | cbe61e524aa4070794fbbb609707b1e0777db92198594bb717760c76d2f511b0 |

Local results (Python 3.12.16, OpenSSL ephemeral test signer, libsodium
1.0.18): `GITHUB_ACTIONS=true GITHUB_EVENT_NAME=pull_request python -m
unittest discover -s tests -p test_key_ceremony.py -v` 22/22; full
`python -m unittest discover -s tests -v` under same environment 108/108,
zero skips. Both crypto proof lines emitted. Individually simulated missing
OpenSSL and libsodium caused R06 gate failures. A real installed library
explicit path and SHA-256 pin accepted a disposable signed R06 fixture.

Residual limits: caller-supplied owner/current-head pin and trusted clock,
no durable anti-rollback/head distribution or identity proof, no real key
custody or enrollment, no owner rotation or revoked-entry resurrection
within this chain, 32-block cap; owner replacement does not require old-key
consent (proposed recovery policy), new-key proof mandatory. Trusted host
and native loader/TOCTOU/transitive dependencies remain assumptions.
No real private key or authorization, no release claim. Independent R06
review, exact-head hosted proof, current base and explicit owner signoff
are required. Existing worker/Pages workflow risk remains separate.
