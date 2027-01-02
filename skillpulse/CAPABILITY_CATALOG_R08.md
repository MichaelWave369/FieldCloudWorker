# R08 - Capability Catalog v1 (bounded specification)

Controlling scope: Operation FieldCloud Ascension R08. Exact main base `67f9e5c16d0548f0401429436cdf7c3f2a14d27d`; R07 PR #10 merged. No private skill instructions, credentials, real skill identities or conversations. This descriptor catalog is fictional and read-only; no runtime, network discovery, installation, invocation, grant, enrollment or production integration.

| Requirement | Implementation | Verification |
|---|---|---|
| R08-01 versioned, bounded metadata | catalog.mjs validateCatalog | exact structural and invalid-input fixtures |
| R08-02 contracts, dependencies and compatibility | versioned descriptors | valid, disallowed fields and malformed references |
| R08-03 evidence and execution classification | fixed false authority, descriptor-only, not-runtime-verified | forged authority and status refusal |
| R08-04 inspectable view | catalog.html linked from Observatory | mock DOM text-only rendering and fail-closed invalid catalog |

## Normative wire schema

An ordinary JSON object with exactly schema (skillpulse.capability-catalog.v1), classification (fictional-fixture-only), authority_granted (false), skills (1–32 objects). Each skill has exactly:

- id: lower-case ASCII identifier 1–48 characters, starting with a letter, then letters, digits or hyphens.
- version: three decimal components 0–9999, no leading zero or ranges.
- capabilities: 1–3 distinct values from inspect-metadata, compare-contracts, summarize-evidence.
- input, output: exact objects {schema: identifier, version: exact version}.
- dependencies: 0–8 distinct {id,version} references. Catalog validity is structural; dependency presence, version conflicts and cycles are explicitly deferred to R09/R11.
- compatibility: exact {runtime:"offline-fixture",contract_policy:"exact-version"}.
- execution: descriptor-only. verification: not-runtime-verified.
- evidence_refs: 1–8 distinct fixture: labels (identifier suffix up to 64 characters). Labels do not establish execution or evidence authenticity.

Skill identity is unique by id + exact version. Separate versions may coexist for offline comparison. Validator rejects unknown keys, unknown classifications, sparse arrays, wrong types and duplicate identity/reference/capability. No untrusted text import; static bundled fixtures only, validated and copied to frozen values. Neither hashes nor labels confer authority.

## Scope and evidence boundary

Only the public static catalog/view, linking navigation, documentation and offline regression tests change. Existing observation receipt files, R04–R06 trust code, worker workflows and permissions are untouched. Historical archive remains byte-exact. R09 will assess compatibility rather than infer it from presence. R10–R12 are not implemented by this rung. Browser and Node checks do not establish actual skill compatibility or runtime readiness.

Verification: `node --test tests/test_catalog.mjs` and `python -m unittest discover -s tests -v`; hosted PR must run Node tests. Independent exact-head review and hosted gate required before merge.
