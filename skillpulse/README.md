# Operation SkillPulse369 — R01 candidate

A narrow, fixed, review-only worker for portable Parallax-inspired checks.
This is **not** a general skill interpreter, full implementation of the
Parallax skills, model inference, PhiBot runtime, permission grant, or
agent instruction channel. No private skill text or credentials are included.

## Registry

| Projection | Fixed scope | Evidence boundary |
| --- | --- | --- |
| Drift Compass Lite | Compare seven original worker/manifest files against SHA-256 pins from commit `7c19cbd4ee35c6f29322658e24906fbc77af59a4` | Byte equality, not semantic alignment or a whole-project audit |
| GitHub Relay Watch | Inspect the current cloud observation receipt, freshness and optionally one matching Actions run | No PR review, merge-readiness or independent attestation claim |
| Continuity Ark Sentinel | Strictly inspect status/history/Scout sidecar consistency, bounded history and byte digests | Not a repository backup or long-term archive |

The seed pins are a candidate preservation baseline based on that repository
snapshot, not an independently authenticated or owner-accepted specification.
Changes or missing baseline files are visible and prevent the live lookup.
Re-baselining requires a separate reviewed change, not an automatic update.

## Execution

```sh
# Offline, only fixed public files in this checkout; never sends a request:
python worker/skillpulse.py
# Explicit opt-in: at most one unauthenticated GET to the fixed GitHub run endpoint:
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
byte digests and static path names; no source payloads or exception strings.

## Qualification / next steps

- Review the candidate PR and test result on the exact head.
- Merge only with separate owner authorization. Manually dispatch once after
  merge and inspect the real artifact (including HOLD if evidence is stale).
- Do not schedule, widen target repositories or add skill/inference providers
  until independent review of that pilot. Preserve the original consumer schemas.
- The baseline does not attest to this runner itself, package authorship,
  release security or all project contents. The next project should address
  independently pinned skill manifests, PR evidence and bounded target registry
  before any fleet rollout.
