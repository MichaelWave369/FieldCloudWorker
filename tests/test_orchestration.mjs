import test from "node:test";
import assert from "node:assert/strict";
import {CATALOG,CAPABILITIES} from "../docs/skillpulse/catalog.mjs";
import {simulateCatalog,simulateFixture,installSimulation,SIM_SCENARIOS} from "../docs/skillpulse/orchestration.mjs";
const goal="fixture-summary@1.0.0",copy=()=>JSON.parse(JSON.stringify(CATALOG)),codes=r=>r.issues.map(x=>x.code);
test("nominal chain deterministic, exact order and mock labels, no live claims",()=>{
 const r=simulateFixture("normal");assert.deepEqual(r,simulateFixture("normal"));assert.equal(r.status,"simulated");
 assert.deepEqual(r.trace.map(x=>x.descriptor),["fixture-metadata@1.0.0","fixture-compare@1.0.0",goal]);
 assert.equal(r.trace[0].input_label,"mock:fixture-seed@1.0.0");
 for(let i=1;i<r.trace.length;i++)assert.equal(r.trace[i].input_label,r.trace[i-1].output_label);
 for(const flag of ["authority_granted","live_execution","runtime_verified","executable_workflow_generated"])assert.equal(r[flag],false);
 assert.equal(r.model_calls,0);assert.equal(r.remote_dispatches,0);
});
test("seven held scenarios all trace-empty and explicit",()=>{
 const expected=["MISSING_PREREQUISITE","VERSION_CONFLICT","CONTRACT_SCHEMA_MISMATCH","CAPABILITY_UNSUPPORTED","DEPENDENCY_CYCLE","STEP_BUDGET_EXCEEDED","FAN_IN_UNSUPPORTED"];
 for(let i=1;i<SIM_SCENARIOS.length;i++){const r=simulateFixture(SIM_SCENARIOS[i]);assert.equal(r.status,"held");assert.equal(r.trace.length,0);assert.ok(codes(r).includes(expected[i-1]));}
});
test("budget exact boundary, no mock partial outcome, malformed request refused",()=>{
 assert.equal(simulateCatalog(CATALOG,goal,CAPABILITIES,3).trace.length,3);
 for(const n of [0,1,2])assert.deepEqual(simulateCatalog(CATALOG,goal,CAPABILITIES,n).trace,[]);
 for(const n of [-1,33,NaN,"3",1.5])assert.throws(()=>simulateCatalog(CATALOG,goal,CAPABILITIES,n));
 assert.throws(()=>simulateFixture("live"));assert.throws(()=>simulateCatalog(CATALOG,goal,["exec"]));
 assert.throws(()=>simulateCatalog(CATALOG,"not-a-ref"));
});
test("full closure bounds, missing root and unrelated descriptor",()=>{
 const v=copy(),template=v.skills[0];v.skills=[];
 for(let i=0;i<32;i++){v.skills.push({...structuredClone(template),id:"fixture-chain-"+i,input:{schema:i?"fixture-output-"+(i-1):"fixture-seed",version:"1.0.0"},output:{schema:"fixture-output-"+i,version:"1.0.0"},dependencies:i?[{id:"fixture-chain-"+(i-1),version:"1.0.0"}]:[]});}
 assert.equal(simulateCatalog(v,"fixture-chain-31@1.0.0",CAPABILITIES,32).trace.length,32);
 assert.equal(simulateCatalog(v,"fixture-chain-31@1.0.0",CAPABILITIES,31).status,"held");
 v.skills[0].dependencies=[{id:"fixture-chain-31",version:"1.0.0"}];assert.ok(codes(simulateCatalog(v,"fixture-chain-31@1.0.0")).includes("DEPENDENCY_CYCLE"));
 assert.ok(codes(simulateCatalog(CATALOG,"fixture-absent@1.0.0")).includes("MISSING_PREREQUISITE"));
 const x=copy();x.skills.push({...structuredClone(x.skills[0]),id:"unrelated",dependencies:[{id:"missing",version:"1.0.0"}]});
 assert.deepEqual(simulateCatalog(x,goal),simulateCatalog(CATALOG,goal));
});
test("wrong seed, multiple versions and version mismatch hold",()=>{
 const x=copy();x.skills[0].input.version="2.0.0";assert.ok(codes(simulateCatalog(x,goal)).includes("SEED_CONTRACT_MISMATCH"));
 x.skills[1].input.version="2.0.0";assert.ok(codes(simulateCatalog(x,goal)).includes("CONTRACT_VERSION_MISMATCH"));
 x.skills.push({...structuredClone(x.skills[0]),version:"2.0.0"});x.skills[2].dependencies.push({id:"fixture-metadata",version:"2.0.0"});
 assert.ok(codes(simulateCatalog(x,goal)).includes("MULTIPLE_VERSIONS"));
});
test("DOM switches to held without stale trace, invalid selection clears",()=>{
 class E{constructor(){this.children=[];this.dataset={};this.events={};this.value="normal";this.textContent="";}
 append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}addEventListener(k,f){this.events[k]=f}}
 const nodes={"sim-scenario":new E(),simulation:new E()},doc={getElementById:k=>nodes[k],createElement:()=>new E()};
 installSimulation(doc);assert.equal(nodes.simulation.dataset.state,"simulated");nodes["sim-scenario"].value="cycle";nodes["sim-scenario"].events.change();assert.equal(nodes.simulation.dataset.state,"held");
 nodes["sim-scenario"].value="live";nodes["sim-scenario"].events.change();assert.equal(nodes.simulation.children.length,1);
});
