# Operation SkillPulse369 — R02 diagnostic candidate

A narrow, fixed, review-only worker for portable Parallax-inspired checks.
This is **not** a general skill interpreter, full implementation of the
Parallax skills, model inference, PhiBot runtime, permission grant, or
agent instruction channel. No private skill text or credentials are included.

## Registry

| Projection | Fixed scope | Evidence boundary |
| --- | --- | --- |
| Drift Compass Lite | Compare seven original worker/manifest files against SHA-256 pins from commit `7c19cbd4ee35c6f29322658e24906fbc77af59a4` | Byte equality, not semantic alignment or a whole-project audit |
| GitHub Relay Watch | Inspect the current cloud observation receipt, freshness and optionally one matching Actions run with bounded acquisition diagnostics | No PR review, merge-readiness or independent attestation claim |
| Continuity Ark Sentinel | Strictly inspect status/history/Scout sidecar consistency, bounded history and byte digests | Not a repository backup or long-term archive |

The seed pins are a candidate preservation baseline based on that repository
snapshot, not an independently authenticated or owner-accepted specification.
Changes or missing baseline files are visible and prevent the live lookup.
Re-baselining requires a separate reviewed change, not an automatic update.

## Execution

```sh
# Offline, only fixed public files in this checkout; never sends a request:
python worker/skillpulse.py
# Explicit opt-in: one unauthenticated GET, at most one transient retry:
python worker/skillpulse.py --live-run-correlation
python -m unittest discover -s tests -v
```

The registry is statically declared in `worker/skillpulse.py`. No plugin
installation, dynamic imports of supplied skills, shell execution requests,
free-form URLs, arbitrary repo targets or caller-supplied credentials.
No repository writes, dispatches, merge actions or model calls.
The existing observation workflow, schedule and public schemas are unchanged.

The separate **SkillPulse369 Manual Review** workflow is opt-in only (main
branch of the original repository); no schedule. It checks out the exact
dispatch commit, runs tests without credentials persisted in Git, executes
the fixed review and uploads one sanitized JSON report (3-day artifact retention).
Artifact publication to GitHub Actions is the intended output side effect;
the runner itself performs no network writes. Treat artifacts and public
GitHub logs as public. The generated report is not committed or deployed.

A successful job means a report was produced and uploaded, not necessarily
that all checks passed. Inspect the report's `overall` and individual
dispositions: `HOLD` is the default when evidence is missing, stale, failed
or uncorrelated; `REVIEW_ONLY` conveys no authority. The eight-hour window
uses an untrusted source timestamp with five-minute future tolerance.
An Actions run correlation is not a signature or proof of measurement truth.
Inputs are never executed as commands; malformed/oversized data is refused.
The report includes only fixed fields, run identity, outcome, freshness,
byte digests, static path names, allowlisted diagnostic codes and optional
numeric HTTP status; no source payloads or exception strings.

## R02 diagnostic contract

First Flight (R01 run [53122727344](https://github.com/MichaelWave369/FieldCloudWorker/actions/runs/53122727344))
actually returned HOLD on the live GET while the baseline and snapshot matched.
The captured source run metadata later correlated when supplied separately
through the GitHub connector to an offline replay. This narrowed the unknown
cause to the acquisition/validation path; it did not establish whether a rate
limit, transport failure or response mismatch occurred.

R02 emits the versioned `skillpulse.review.v0.2` artifact; R01 receipts remain
historical v0.1 records. The original FieldDeck status/history and PhiBot
mission schemas remain unchanged. The Relay Watch projection is v0.2.
The report declares the maximum public GET budget and actual attempt count.
Each acquisition attempt records a closed diagnostic code and optionally
a bounded numeric HTTP status. Successful acquisition and successful identity
correlation are distinct. Field-level correlation failure codes name only
the failing criterion, never the actual upstream value.

- A maximum of two attempts to the **same fixed** unauthenticated GitHub run
  URL, with one fixed one-second pause on a transient timeout, network failure,
  408, 500, 502, 503 or 504 only. Each attempt retains the ten-second socket
  timeout and 100,000-byte response cap; the workflow has the existing
  five-minute outer deadline. No retry of rate limits, upstream Retry-After
  signals, redirects, permission or TLS refusal, malformed response, or
  identity mismatch. No credentials, alternate host, proxy workaround or
  bypass of rate limits. A 403 without a rate-limit signal remains forbidden.
- Accept JSON or GitHub vendor JSON; request identity encoding and refuse
  other encodings. Reject empty, oversized, malformed or duplicate-key JSON.
- Exhausted or non-retryable acquisition failures remain HOLD. A received
  response can still be HOLD if metadata correlation, freshness or outcome
  fails. No green result is synthesized from an earlier report.

This changes the manual advisory artifact only. Its diagnostics are not
proof of remote cause or identity and do not confer authority.

## Qualification / next steps

- Review the R02 candidate PR and test result on the exact head.
- Merge only with the owner-approved GMED gate. Manually dispatch once after
  merge and inspect the real artifact (including HOLD if evidence is stale).
- Do not schedule, widen target repositories or add skill/inference providers
  until independent review of that pilot. Preserve the original consumer schemas.
- The baseline does not attest to this runner itself, package authorship,
  release security or all project contents. The next project should address
  independently pinned skill manifests, PR evidence and bounded target registry
  before any fleet rollout.

## R03 Fleet Observatory

The static `docs/skillpulse/` page links from the existing dashboard.
It uses same-origin, bounded GETs of the existing public status/history,
the archive index and exact historical report files, and a fixed registry.
No credentialed requests or repository writes. Refresh requests new source
receipts; a one-minute local timer updates age without network polling.
Freshness uses the browser clock and an eight-hour display threshold, warning
during the final hour and flagging future-dated receipts as clock skew.
The six-hour cron is context only. History mixes scheduled, manual and
push-triggered publications; measured receipt intervals are not scheduler
latency, uptime or missed-job counts. The source window contains up to 30
receipt summaries. No new schedule is enabled.

Archive custody: two actual SkillPulse manual-run artifacts were retrieved
through the GitHub connector, their ZIP SHA-256 values checked against GitHub
artifact metadata, and the single JSON member preserved **byte-for-byte**.
The index pins run ID, artifact ID, workflow head SHA, ZIP digest and report
digest. Original ZIPs remain in GitHub Actions subject to artifact retention;
only the exact JSON member and these public provenance fields are retained in
this repository. The browser recomputes the report SHA-256 using Web Crypto
and checks a bounded, non-authority display projection. A matching hash is
not a signature, independent measurement attestation, or new skill review.
Only reviewed imports may extend this archive; no automatic publication.

Seed imports:
- [R01 First Flight](https://github.com/MichaelWave369/FieldCloudWorker/actions/runs/53122727344): HOLD.
- [R02 Second Flight](https://github.com/MichaelWave369/FieldCloudWorker/actions/runs/53177544099): REVIEW_ONLY.

Registry: FieldCloudWorker uses local public receipts. FieldDeck, FieldAccord,
PhiBot and SuperPhiVessel are explicitly candidate-only; no fleet network fetch,
runtime enrollment, access grant or cross-repository action. Registry expansion
and scheduled skill execution require separate reviewed authorization.

Validation: `python -m unittest discover -s tests -v` (includes exact archive
pins; invokes offline Node model tests if Node is available);
`node --test tests/test_observatory.mjs`. Run a static server for local UI
inspection: `python -m http.server 8765 --directory docs`.
No change to the original observation or manual skill workflow, baseline,
receipt contracts, or publisher permissions.

### R03 review repair — rerun compatibility

The worker publishes observations, not a unique run-ID set: a GitHub rerun
can publish a new row under the same run ID. The observatory counts retained
publications and distinct run IDs separately, including rerun gaps in its
interval measurements. Chronology, matching latest receipt, duplicate JSON
keys and malformed timestamps remain fail-closed. Unit tests now construct
deterministic synthetic status/history fixtures instead of depending on
mutable production receipt files. The original worker and its CI schedule
are unchanged.


## R07 Fleet Observatory — Evidence Desk

The page's read-only **Publication timeline** shows the retained set of up
to 30 validated publication rows in reverse chronological order, including
repeated workflow run IDs. Filter by all, OK or error publications.
Each row shows its source run link, receipt time, observation outcome,
task counts, and interval from the preceding retained publication; the
oldest retained row has no known predecessor. Latest task outcomes are
from the matching status receipt, not independent task execution.
The retained counts and intervals are not uptime, availability, or
missed-schedule metrics.

The explicit **Download evidence JSON** control produces a local
`skillpulse.observatory-evidence.v0.1` file from the complete validated
status/history pair, regardless of the timeline filter. It includes the
browser projection time, latest receipt/freshness, fixed task outcomes,
bounded publication rows and summary, SHA-256 hashes of the exact source
response bytes (not reserialized JSON), and explicit no-authority flags.
The export does not include arbitrary task details or raw source payloads.
It performs no additional network fetch, upload, or repository write.
Hashes are reproducibility aids, not authentication or independent
measurement. Stale or future-dated valid receipts remain visible and are
labeled as such; malformed or mismatched source pairs clear the view and
disable export. Missing Web Crypto prevents export without inventing a
digest. Concurrent refreshes accept only the latest request; a pending
export cannot download superseded data.

The new deterministic Node tests cover the projection, filtering, exact
byte digests, freshness and sample bounds, malformed inputs, mock DOM
events, local download, invalid refresh and out-of-order refresh results.
Hosted PRs must execute the Node tests (no missing-Node skip in PR CI).
The original status/history/mission, archive, registry, R04–R06 trust
verifiers, observation worker, workflow, permissions and schedule remain
unchanged. No real enrollment, new platform integration, or authority.

## R08 Skill Capability Catalog

[Read-only catalog](../docs/skillpulse/catalog.html) and [versioned contract](CAPABILITY_CATALOG_R08.md).
Three fictional descriptors with input/output contracts, exact-version dependencies and explicit no-authority classification. Structural validation is deterministic; no runtime invocation, compatibility certification, private skills, enrollment or network discovery.

## R09 Compatibility Laboratory

[Offline lab](../docs/skillpulse/compatibility.html) and [contract](COMPATIBILITY_LAB_R09.md). Compare exact input/output contracts, transitive dependencies and fictional environment capabilities. Incompatible and unknown remain explicit, and no assessment grants authority.

## R10 Cross-Repository Evidence Bridge

[Evidence bridge](../docs/skillpulse/evidence-bridge.html) and [source mapping contract](EVIDENCE_BRIDGE_R10.md). Seven exact public source pins, four direct consumer contracts, three conceptual mapping candidates and one unknown. Local fictional scenario reports preserve repeated-run and skipped-local discrepancies, never imply import or authorization.

## R11 Simulated Skill Orchestration

[Offline rehearsal](../docs/skillpulse/orchestration.html) and [contract](SIMULATED_ORCHESTRATION_R11.md). Ordered fictional dependency trace, exact compatibility and conservative budget holds. No actual skill invocation, model calls, network or executable workflow generation.

## R12 Supervised Pilot Readiness

[Read-only readiness assessment](../docs/skillpulse/readiness.html) and [pilot gate proposal](SUPERVISED_PILOT_READINESS_R12.md). Historical R08–R11 ledger, architecture, compatibility matrices, explicit negative evidence and open risks. Live pilot remains HELD. No authorization, installation, enrollment, production activation or real workflow.
