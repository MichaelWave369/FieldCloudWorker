import test from "node:test";
import assert from "node:assert/strict";
import {CATALOG,CAPABILITIES} from "../docs/skillpulse/catalog.mjs";
import {assessCompatibility,scenario,installCompatibility,SCENARIOS} from "../docs/skillpulse/compatibility.mjs";
const a="fixture-metadata@1.0.0",b="fixture-compare@1.0.0",c="fixture-summary@1.0.0";
const copy=()=>JSON.parse(JSON.stringify(CATALOG));
const codes=r=>r.issues.map(x=>x.code);
test("exact compatible report deterministic and explicitly non-authorizing",()=>{
 const r=assessCompatibility(CATALOG,a,b);
 assert.equal(r.status,"fixture-compatible");assert.equal(r.authority_granted,false);assert.equal(r.runtime_verified,false);
 assert.deepEqual(r,assessCompatibility(CATALOG,a,b));assert.deepEqual(r.inspected,[b,a].sort());
 assert.equal(assessCompatibility(CATALOG,b,c).status,"fixture-compatible");
});
test("all fixture scenarios expose conservative classifications",()=>{
 const expect=["fixture-compatible","unknown","incompatible","incompatible","incompatible"];
 for(let i=0;i<SCENARIOS.length;i++){const {catalog,supported}=scenario(SCENARIOS[i]);assert.equal(assessCompatibility(catalog,a,b,supported).status,expect[i]);}
});
test("schema/version, known missing version, and unknown identifier distinct",()=>{
 let x=copy();x.skills[1].input.version="2.0.0";
 assert.deepEqual(codes(assessCompatibility(x,a,b)),["CONTRACT_VERSION_MISMATCH"]);
 assert.equal(assessCompatibility(x,a,"fixture-compare@2.0.0").status,"incompatible");
 assert.equal(assessCompatibility(x,a,"fixture-missing@1.0.0").status,"unknown");
 assert.ok(codes(assessCompatibility(CATALOG,a,c)).includes("CONTRACT_SCHEMA_MISMATCH"));
});
test("transitive dependency, multiple versions, cycles and mixed precedence",()=>{
 let x=copy();x.skills[0].dependencies=[{id:"fixture-absent",version:"1.0.0"}];
 assert.ok(codes(assessCompatibility(x,b,c)).includes("DEPENDENCY_MISSING"));
 x=copy();x.skills[0].dependencies=[{id:"fixture-summary",version:"1.0.0"}];
 assert.ok(codes(assessCompatibility(x,a,b)).includes("DEPENDENCY_CYCLE"));
 x=copy();x.skills.push({...x.skills[0],version:"2.0.0"});x.skills[1].dependencies.push({id:"fixture-metadata",version:"2.0.0"});
 assert.ok(codes(assessCompatibility(x,a,b)).includes("MULTIPLE_VERSIONS"));
 x=copy();x.skills[1].dependencies.push({id:"fixture-absent",version:"1.0.0"});assert.equal(assessCompatibility(x,a,b,[]).status,"incompatible");
});
test("unrelated descriptors do not contaminate the pair; malformed request refused",()=>{
 let x=copy();x.skills[2].dependencies=[{id:"fixture-absent",version:"1.0.0"}];
 assert.deepEqual(assessCompatibility(x,a,b),assessCompatibility(CATALOG,a,b));
 for(const args of [["bad",b,CAPABILITIES],[a,b,["execute"]],[a,b,["inspect-metadata","inspect-metadata"]],[a,b,new Array(1)]])
 assert.throws(()=>assessCompatibility(CATALOG,...args));
 x.schema="other";assert.throws(()=>assessCompatibility(x,a,b));
});
test("DOM scenario and selection update report, invalid input clears prior status",()=>{
 class E{constructor(){this.children=[];this.dataset={};this.value="";this.events={};this.textContent="";}
 append(...v){this.children.push(...v)} replaceChildren(...v){this.children=v} addEventListener(k,f){this.events[k]=f}}
 const nodes=Object.fromEntries(["compatibility-report","source","target","scenario"].map(k=>[k,new E()]));
 nodes.scenario.value="normal";const doc={getElementById:k=>nodes[k],createElement:()=>new E()};
 installCompatibility(doc);const root=nodes["compatibility-report"];
 assert.equal(root.dataset.state,"fixture-compatible");
 nodes.scenario.value="missing-dependency";nodes.scenario.events.change();assert.equal(root.dataset.state,"unknown");
 nodes.scenario.value="capability-limited";nodes.scenario.events.change();assert.equal(root.dataset.state,"incompatible");
 nodes.source.value="malformed";nodes.source.events.change();assert.equal(root.dataset.state,"unknown");assert.equal(root.children.length,1);
});
