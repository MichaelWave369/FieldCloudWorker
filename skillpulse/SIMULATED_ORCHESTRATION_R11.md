# R11 - Simulated Skill Orchestration v1

Base bf43010eda0ea0c42eb6bb0b68d77c52b66f985b after R10 #14 and original public observation update. No executable workflow generation. Fictional descriptor-only catalog is controlling; R09 exact compatibility comparisons reused for dependency edges.

| Requirement | Implementation | Verification |
|---|---|---|
| R11-01 dependency ordering | bounded depth-first inspect, sorted dependency keys, unique completed descriptors | exact chain, cycle, missing, max depth |
| R11-02 compatible inputs and explicit holds | R09 pair contract checks; exact seed, versions/capabilities and fan-in restriction | missing, version/schema, unsupported, ambiguous fan-in |
| R11-03 bounded simulation | 0–32 max steps, max catalog 32, at most 256 edges; no partial trace on hold | budget exact boundary and invalid |
| R11-04 trace visualization | fixed scenario selector; text-only UI and mock labels | DOM readback and invalid scenario |

Pure simulateCatalog accepts validated R08 fictional descriptor catalog, bounded goal id@version, capability subset checked by R09, maxSteps integer 0–32. Traverse selected dependency closure without running any skills, check missing ID/version, cycle, multiple versions, capability subset, source output/target input schema+version; root input must be fixture-seed@1.0.0. Multiple dependent inputs conservatively held because no aggregation semantics exist. No arbitrary imported catalog in UI. A complete validated chain within budget emits only deterministic mock contract labels, not audio, commands, model prompts, executable plans, or real payloads. Any blocker means held with zero trace rows. Irrelevant descriptors are not assessed.

Output skillpulse.simulated-orchestration.v1 fictional-fixture-only with goal, supported, step_budget, candidate_count, status held/simulated, fixed issue codes, ordered mock-only trace rows (index, descriptor, depends_on, input_label, output_label, outcome SIMULATED). Authority, live_execution, runtime_verified, executable_workflow_generated false, model_calls and remote_dispatches zero. A successful hypothetical trace does not certify real output, installation, runtime compatibility, production deployment or Council admission.

Existing worker, workflows, R06 trust, archives, receipt data/contracts, and external repositories unchanged. R12 will assess remaining gates, not activate a pilot.
