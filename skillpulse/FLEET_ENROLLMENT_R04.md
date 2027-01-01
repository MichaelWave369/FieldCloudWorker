# SkillPulse369 R04 — voluntary fleet evidence contract

Version: **0.1 candidate**. Controlling scope: R03's review-only registry and
owner direction to continue into voluntary fleet enrollment. This milestone
implements an **offline enrollment preflight**, not enrollment. The R03
registry remains unchanged; neither the fixture nor the verifier grants any
capability. The original cloud worker and both workflows remain untouched.

## Protocol

A candidate repository can prepare an offer and a receipt using this
contract. An independently trusted reviewer may compare the exact files,
verify provenance and the claimed checks by separate means, and supply a
review pin out of band. This verifier compares the three local files. **An
attacker able to replace all three can generate a matching triple**; the pin
must come from an independently authenticated source for a human to rely on
it. The verifier does not fetch GitHub, authenticate publishers or reviewers,
validate commit existence, validate execution of checks, or keep replay
state. A review PR number is a claimed reference in FieldCloudWorker, never
an authenticated approval.

All inputs are exact UTF-8 JSON object bytes, 1–4096 bytes per file. No number
tokens, duplicate keys, unexpected fields, nested structures deeper than 12,
arbitrary URLs, commands, executable payloads, credentials or free-text
observational details. Timestamps are UTC strings YYYY-MM-DDTHH:MM:SSZ with
strict calendar/time validation. Digest strings are lowercase SHA-256 of
**exact raw bytes**, including any whitespace. Source commits are claimed
40-character lowercase hexadecimal Git commit IDs, not branch names.

### 1. Offer — `skillpulse.fleet-offer.v0.1`

| Field | Rule |
|---|---|
| schema | Exact value above |
| repository | Exact registered candidate below |
| role | Matching frozen role |
| source_commit | Claimed immutable Git commit ID |
| issued_at | UTC issuance time |
| expires_at | UTC expiry; greater than issuance, at most 30 days later |
| check_ids | Ordered unique list of 1–4 supported check identifiers |
| authority | Literal string `none` |

| Candidate repository | Exact role |
|---|---|
| MichaelWave369/FieldDeck | OBSERVATION_DISPLAY |
| MichaelWave369/FieldAccord | GOVERNANCE_REVIEW |
| MichaelWave369/PhiBot | SCOUT_EVIDENCE |
| MichaelWave369/SuperPhiVessel | EVIDENCE_CONSUMER |

Supported check IDs: `HEARTBEAT`, `REPO_LAYOUT`, `CONTRACT_FORMAT`,
`ARTIFACT_HASH`. These are a narrow vocabulary of claims, not runnable
commands. Adding another repository, role or check ID requires a separately
reviewed revision. FieldCloudWorker is not a candidate: its own publication
path is unchanged.

### 2. Receipt — `skillpulse.fleet-receipt.v0.1`

| Field | Rule |
|---|---|
| schema | Exact value above |
| repository, source_commit | Exactly match offer |
| offer_sha256 | Digest of raw offer bytes |
| observed_at | Within offer interval, inclusive start/exclusive end; no later than evaluation time |
| checks | Exact ordered list corresponding to offer check_ids |
| authority | Literal string `none` |

Each checks item contains exactly `id` and `state` strings. State is
`PASS`, `FAIL`, or `UNKNOWN`. These describe candidate **claims**, not
validated execution. Any non-PASS claim means HOLD even if the pin matches.

### 3. Review pin — `skillpulse.fleet-review-pin.v0.1`

| Field | Rule |
|---|---|
| schema | Exact value above |
| repository, source_commit | Exactly match offer and receipt |
| offer_sha256, receipt_sha256 | Exact raw byte hashes |
| reviewed_at | Not before observation, not later than evaluation time |
| review_pr_number | Claimed FieldCloudWorker PR reference; positive decimal string, 1–10 digits |
| decision | Literal string `REVIEW_ONLY` |

This is a separate input, **not** a certificate, signature, GitHub
approval, enrollment or authorization. The requester must independently
confirm its identity and origin. A self-supplied pin may be internally
consistent, but that is all a matching result means.

## Evaluation and fail-closed rules

The caller provides an explicit UTC reference clock; it must be a trusted
current time for operational freshness use. Test fixtures deliberately use
a historical fixed clock. At evaluation time, the offer must be active;
receipt age must be at most eight hours; no future observations or reviews
are permitted. Untrusted, backdated, or replayed evaluation time is outside
the verifier's trust boundary. Identical inputs produce identical results;
this stateless CLI does not provide replay rejection.

- `REVIEW_ONLY / PIN_MATCHED` (exit 0): valid schemas, matching bytes,
  consistent references and time windows, all **claimed** checks PASS.
- `HOLD` (exit 1): invalid, missing, oversized, stale, mismatched,
  non-PASS or otherwise unaccepted input. Static reason codes, no raw
  rejected data or exception text are emitted.
- Every result has `authority_granted`, `enrollment_granted`,
  `source_verified`, `review_verified` and `check_claims_verified`
  set to false. No output is an execution, admission or approval token.

Caller supplies exactly three local regular files. No remote downloads,
network access, repository writes, shell commands, dependency installation,
automatic publishing, credential use, fleet dispatch or model inference.
The CLI prints a result; it does not write one to disk. It never reads a
path discovered in data. Bounds: 4096 bytes x three inputs, one verification
per CLI invocation.

## Reproducible fictional example

The committed `tests/fixtures/fleet_r04/` files are **synthetic test data**.
FieldDeck is the chosen candidate name; its all-ones source commit and
9999999999 review PR reference are deliberately fictional. They do not
establish that FieldDeck volunteered, ran a check or was reviewed.

```sh
python worker/fleet_enrollment.py \
  --offer tests/fixtures/fleet_r04/offer.json \
  --receipt tests/fixtures/fleet_r04/receipt.json \
  --review-pin tests/fixtures/fleet_r04/review-pin.json \
  --as-of 2027-01-01T02:00:00Z
python -m unittest discover -s tests -p 'test_fleet_enrollment.py' -v
```

Expected: REVIEW_ONLY, PIN_MATCHED, all five flags false. Replace the
reference clock with 2027-01-01T09:00:01Z and expect HOLD / RECEIPT_STALE.

## Review gates and requirement register

| ID | Requirement | Implementation and proof hook |
|---|---|---|
| FE-01 | Fixed candidate and exact role/check vocabulary | CANDIDATES, CHECK_IDS, test_four_frozen_candidates, test_unregistered_and_local_observer_refused, test_offer_check_set |
| FE-02 | Strict bounded schemas and safe failure | parse, read_bounded, test_duplicate_escaped_key_and_nested_key, test_size_encoding_number_limits, test_unknown_fields_and_schema_refused |
| FE-03 | Byte digest and source binding | verify, test_golden_fixture_pins, test_tampering_whitespace_changes_exact_digest, test_commit_and_source_mismatch |
| FE-04 | Explicit freshness and temporal bounds | instant, verify, test_bad_clock, test_freshness_boundary, test_offer_temporal_window, test_future_receipt_and_future_or_early_review |
| FE-05 | Review-only outcome, no authority | result, main, test_authority_inflation_refused_even_when_repinned, test_nonpass_is_hold_even_with_matching_pin, test_cli_exit_and_no_authority |
| FE-06 | No live integrations or changes to baseline | standalone standard-library CLI, exact baseline file comparison, independent review |

Deferred, not authorized by this candidate: FE-07 authenticated owner-approved
enrollment registry and revocation; FE-08 trusted source and reviewer identity
verification; FE-09 replay/cursor custody; FE-10 authenticated live collection,
cross-repository workflows, UI publication or new schedules. A human must
approve each actual source and review boundary before these are implemented.
