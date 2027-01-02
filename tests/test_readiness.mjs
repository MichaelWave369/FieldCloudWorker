import test from "node:test";
import assert from "node:assert/strict";
import {buildReadiness,renderReadiness} from "../docs/skillpulse/readiness.mjs";
import {CATALOG} from "../docs/skillpulse/catalog.mjs";
import {SCENARIOS} from "../docs/skillpulse/compatibility.mjs";
import {BRIDGE_SCENARIOS} from "../docs/skillpulse/evidence-bridge.mjs";
import {SIM_SCENARIOS} from "../docs/skillpulse/orchestration.mjs";
test("readiness report deterministic, no live approval or activation",()=>{
 const r=buildReadiness();assert.deepEqual(r,buildReadiness());assert.equal(r.readiness,"LIVE_PILOT_HELD");
 for(const k of ["authority_granted","pilot_authorized","production_authorized","live_execution"])assert.equal(r[k],false);
 assert.equal(r.architecture.length,8);assert.equal(r.inventory.length,CATALOG.skills.length);
 assert.ok(r.inventory.every(x=>x.verification==="not-runtime-verified"));
});
test("matrices summarize all original scenario families, preserve unknown and held outcomes",()=>{
 const r=buildReadiness();assert.deepEqual(r.compatibility.map(x=>x.scenario),SCENARIOS);assert.deepEqual(r.bridge.map(x=>x.scenario),BRIDGE_SCENARIOS);assert.deepEqual(r.simulations.map(x=>x.scenario),SIM_SCENARIOS);
 assert.ok(r.bridge.every(x=>x.targets.length===8&&x.targets.some(t=>t.target==="PhiTrust Universal"&&t.status==="unknown")));
 assert.ok(r.bridge.find(x=>x.scenario==="combined").targets.find(x=>x.target==="FieldAccord").blockers.includes("REPEATED_RUN_ID"));
 assert.ok(r.simulations.filter(x=>x.status==="held").every(x=>x.trace_count===0));assert.equal(r.simulations.filter(x=>x.status==="held").length,7);
});
test("historical ledger retains initial main failure and exact repair, no R12 self-attestation",()=>{
 const r=buildReadiness();assert.deepEqual(r.ledger.map(x=>x.pr),[11,12,13,14,15]);
 for(const x of r.ledger){assert.match(x.candidate,/^[a-f0-9]{40}$/);assert.match(x.merged,/^[a-f0-9]{40}$/);assert.equal(x.pr_ci_result,"success");assert.equal(x.hosted_python_tests,113);assert.equal(x.scope,"offline-only");}
 const bad=r.ledger.find(x=>x.pr===12),fix=r.ledger.find(x=>x.pr===13);
 assert.equal(bad.main_ci,53226841815);assert.equal(bad.main_ci_result,"failure");assert.equal(bad.publication_result,"skipped-pending-repair");
 assert.equal(fix.main_ci,53227293402);assert.equal(fix.main_ci_result,"success");
});
test("all human gates and risks remain unqualified, fresh-copy report resists accidental mutation",()=>{
 const r=buildReadiness();assert.equal(r.risks.length,8);assert.ok(r.risks.every(x=>x.status==="open"));
 assert.equal(r.human_approval_checklist.length,8);assert.ok(r.human_approval_checklist.every(x=>x.status==="not-qualified"));
 r.ledger[1].main_ci_result="success";r.inventory[0].capabilities.push("execute");r.human_approval_checklist[0].status="approved";
 const next=buildReadiness();assert.equal(next.ledger[1].main_ci_result,"failure");assert.ok(!next.inventory[0].capabilities.includes("execute"));assert.equal(next.human_approval_checklist[0].status,"not-qualified");
});
test("read-only DOM displays all sections, no action controls or network",()=>{
 class E{constructor(){this.children=[];this.dataset={};this.textContent="";}append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}}
 const root=new E(),doc={createElement:()=>new E()};const old=globalThis.fetch;globalThis.fetch=()=>{throw Error("network prohibited")};
 try{renderReadiness(root,doc);assert.equal(root.dataset.state,"LIVE_PILOT_HELD");assert.equal(root.children.length,9);assert.ok(root.children[7].children[1].children.every(x=>x.textContent.includes("NOT QUALIFIED")));}finally{globalThis.fetch=old;}
});
