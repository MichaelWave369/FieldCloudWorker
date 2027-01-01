# FieldCloudWorker v0.2

A small, governed cloud observation worker for the **Enter the Field** ecosystem. Adapted from Kimi's GitHub Actions scaffold and tested locally before initial deployment.

**Evidence is not authority.** This is not an autonomous LLM agent, a 24/7 service, a general-purpose code executor, or a route into private devices.

## Start the pilot

1. Review and merge the initial pull request.
2. Open repository Settings > Pages and select **GitHub Actions** as the deployment source.
3. Open Settings > Actions > General; the publisher needs **contents: write**. If branch protection blocks direct receipt commits, redesign publication to use a reviewed data branch rather than bypass protections.
4. Open Actions > **FieldCloudWorker Observation Pilot** > **Run workflow**.
5. When the publish job succeeds, visit https://michaelwave369.github.io/FieldCloudWorker/
6. Public data endpoints: https://michaelwave369.github.io/FieldCloudWorker/status.json and https://michaelwave369.github.io/FieldCloudWorker/history.jsonl

**There is intentionally no sample green status.** The dashboard shows a waiting state until a real cloud run publishes an observation.

## What it does

Every 6 hours (GitHub cron: minute 17) or by manual dispatch, a runner checks:
- A local heartbeat
- Presence of three required repository files
- Public GitHub repository issue/PR and star counts through a GET-only request

The observe job has only read permission. Its task allowlist is fixed in code. The independent publish job verifies exactly which receipt fields may be public, appends bounded history (30 summaries maximum), pushes only public data files, and explicitly deploys GitHub Pages.

Failed tasks are recorded without exception messages or tracebacks. The workflow finishes red **after** publishing the failure receipt, so the dashboard can show the issue.

## Local verification

Run these commands in the repo root:

    python -m unittest discover -s tests -v
    python worker/runner.py
    python worker/verify_receipt.py docs/status.json docs/history.jsonl
    python worker/check_health.py docs/status.json

Local runs cannot fetch repo metrics without GITHUB_REPOSITORY, so the third task records skipped_local. These commands generate data files locally.

## Architecture

GitHub schedule / manual dispatch
→ reviewed read-only task registry
→ bounded, schema-validated observation receipts
→ explicit GitHub Pages deployment
→ FieldDeck and FieldAccord consumers (future, review only)
→ separately authorized execution (never implicit)

GitHub Actions is **not guaranteed to run at exact times**. It can be delayed or dropped, and scheduled workflows may be disabled after inactivity. Automatic commits do not reliably prevent disablement. This pilot does not store secrets; all GitHub Pages data and public Actions logs are public.

## Future work

- Confirm the first real Actions run and Pages endpoint.
- Wire a read-only consumer into FieldDeck with explicit validation and a stale warning.
- Emit FieldAccord evidence packets without any implied permission.
- Require human review, explicit authorization, and a separate workflow for any side-effectful tasks.

See [FieldDeck](https://github.com/MichaelWave369/FieldDeck), [FieldAccord](https://github.com/MichaelWave369/FieldAccord), and [SuperPhiVessel](https://github.com/MichaelWave369/SuperPhiVessel).

Enter the Field. Carbon and silicon, building together.


## FCW-03: PhiBot cloud Scout observation (review-only)

A fixed Scout-style mission view of the existing `github_repo_metrics` observation is published as **[docs/phibot_mission.json](docs/phibot_mission.json)** after the next genuine scheduled/manual worker run. No separate PhiBot runtime is deployed in GitHub Actions, no model inference occurs, and there are no arbitrary mission requests. Identity is a namespace reference, **not** proof that the named bot ran.

The mission record is deterministically derived from the already completed worker receipt. It binds the original receipt bytes with SHA-256, reports one of `OBSERVED_OK`/`OBSERVED_ERROR`, expires after eight hours, and carries hard zero model-call, write and authority budgets. The publisher recomputes and validates it before committing and deploying Pages. The preexisting `status.json` / `history.jsonl` schemas are unchanged so downstream FieldDeck, FieldAccord and Vessie observers remain compatible.

The source digest is **not** a signature or operator authorization; it only detects changes relative to the same upstream status bytes. See [FCW-03 contract](docs/FCW-03-PHIBOT-CLOUD-MISSION.md). PhiBot runtime adoption of this untrusted evidence is a separate gate.

## SkillPulse369 — R01 review-only pilot

See [SkillPulse369](skillpulse/README.md) for the opt-in deterministic
Drift Compass Lite, GitHub Relay Watch and Continuity Ark Sentinel projections.
Run locally offline or perform an explicitly requested public run correlation.
The separate manual workflow does not change the existing observation schedule
or public receipt contracts. A skill result is evidence, never authority.

R02 adds bounded public acquisition diagnostics and at most one transient retry.
See the [versioned diagnostic contract](skillpulse/README.md#r02-diagnostic-contract).
The manual workflow remains unscheduled and credential-free.

## SkillPulse369 R03 — Fleet Observatory

The [Fleet Observatory](https://michaelwave369.github.io/FieldCloudWorker/skillpulse/)
reads the existing public receipts without adding a new workflow or schedule.
See [R03 contract](skillpulse/README.md#r03-fleet-observatory) for observation
intervals, two preserved real skill review artifacts, and a candidate-only
five-repository registry. The archive remains historical, not a live skill result.
