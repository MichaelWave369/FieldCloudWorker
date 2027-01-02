# Forge → Wayne: R07 Fleet Observatory Evidence Desk

Candidate, 2027-01-01 (client-local). Main base
`0212dfa6e9099c44434d41c9696467d823341143`.
Objective: make the public observation history more usable without expanding
the worker's execution scope, registry or any trust boundary.

## Scope

- Latest task outcomes, bounded reverse-chronological publication timeline
  and all/error/OK filter; repeated run IDs remain separate publications.
- Local user-initiated JSON export of the entire validated status/history
  receipt pair with exact response-byte SHA-256, browser projection
  time, freshness, outcome, fixed fields and explicit no-authority flags.
- Invalid refresh clears results and disables export; older responses and
  superseded exports do not replace the newer observation.
- Docs and deterministic data-model + mock DOM events; existing Node
  wrapper now cannot skip for missing Node on hosted PRs and prints results.

No R04/R05/R06 verifier, worker, workflow, permission, schedule, registry,
archived report or published receipt changes. No new API, external dependency,
network write, live enrollment or auto-approval. Local export is an explicit
browser action only; hashes are not authentication, and intervals are not
uptime. Browser clock and bounded retention remain limitations.

## Verification

All 46 original main blobs matched the base tree before build; 41 unchanged,
five revised, two added including this receipt. Local Node 24.24.0 and
Python 3.12.16:
- `node --test tests/test_observatory.mjs tests/test_observatory_dom.mjs`:
  15/15 tests, zero skips; includes mock DOM action, filter, local download,
  invalid receipt, refresh race and superseded export.
- `GITHUB_ACTIONS=true GITHUB_EVENT_NAME=pull_request python -m unittest
  discover -s tests -v`: 112/112, zero skips; Node 15/15 nested.
- Local real-browser smoke **unavailable**: Chromium wrapper present but
  actual Chromium binary missing. No screen/layout/browser download
  verification claimed. Mock DOM is functional evidence, not pixel or
  platform proof. Live Pages check remains an independent post-merge step.

| Artifact | SHA-256 |
|---|---|
| docs/skillpulse/index.html | 01c3391fc2699d8f48e734f3218ed9c9916ec04b8f248a16516cb2b289754b61 |
| docs/skillpulse/observatory.mjs | de6351983c758358a9e1790fc4a95a0133fc83a1cfbc095884662c4160f00fac |
| tests/test_observatory.mjs | be37275dfd6f649cba52401083270573b5cdbc80f89a8a14926d0c1cd2f44929 |
| tests/test_observatory_dom.mjs | 5322fff7a4efc478f002bac76d3c8eb0cdacf6cea51079cb0e436cc76b864775 |
| tests/test_observatory.py | d395a5c399c88bb1e7612d93bb4ff5c388b86db8c7fa89dfd9ebd1604c6ddb07 |
| skillpulse/README.md | 80612cd260110c82e50c031c8bce39a98b8e53d7a1f3cd834b410974c20ecf97 |

GMED gate: exact candidate and base, hosted non-skipped unit/Node tests,
independent code review, no unresolved findings, GitHub's enforced branch
rules and owner's bounded auto-GMED request. This is public-observation UI
only, not a trust-policy change. No release claim until merge is confirmed.
