# R09 - Offline Skill Compatibility Lab v1

Base 530ad16b2e690b648d589d444c8c4b099302d9d1, after merged R08 #11 and original observation receipt commit. R08 catalog remains fictional, non-authorizing.

| Requirement | Candidate implementation | Verification |
|---|---|---|
| R09-01 schema and exact input/output compatibility | assessCompatibility | matching and mismatched schema/version fixtures |
| R09-02 missing dependency/version conflict | bounded transitive dependency traversal | missing, wrong version, cycle, duplicate version fixtures |
| R09-03 unsupported capability | known fixed capability subset | limited environment and malformed list refusal |
| R09-04 explicit status and readable report | compatibility.html | scenario selection and mock DOM readback |

Input: R08 validated catalog, source and target as id@exact-version, supported subset of R08 capability enum. Invalid inputs refuse rather than coercing. Source output and target input compare both schema and version. Walk complete transitive dependencies of selected pair, at most 32 descriptors and 256 edges; known identifier with unavailable version is incompatible, absent identifier is unknown; cycles or multiple required versions of an identifier conservatively incompatible. Unsupported declared capabilities are incompatible. Incompatibility takes precedence over unknown, which takes precedence over fixture-compatible. Unrelated descriptors do not affect the selected closure. All issue codes have fixed human-readable explanations, deterministic order, no timestamps or remote checks.

Report schema skillpulse.compatibility-report.v1, classification fictional-fixture-only, authority_granted=false and runtime_verified=false, source, target, sorted supported capabilities, sorted inspected descriptor keys, status and issues (code, subject, detail, message). Not an execution plan or authorization. Browser offers only local bundled scenario variants, no file or network discovery.

No changes to worker, prior trust verifiers, receipts, cloud permissions, workflows, or external repositories. Actual contract payload semantics, installation and runtime behavior are not established. R10-R12 deferred. Verify node --test tests/test_compatibility.mjs and existing Python/Node suites with mandatory hosted PR and separate independent review.
