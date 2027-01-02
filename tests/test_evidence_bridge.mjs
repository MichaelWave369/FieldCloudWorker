import test from "node:test";
import assert from "node:assert/strict";
import {buildBridgeReport,publicContractInventory,installBridge,BRIDGE_SCENARIOS} from "../docs/skillpulse/evidence-bridge.mjs";
const row=(r,id)=>r.mappings.find(x=>x.target===id);
test("eight targets, exact public pins, four direct, three conceptual and one unknown",()=>{
 const p=publicContractInventory();assert.equal(p.length,8);
 assert.equal(p.filter(x=>x.kind==="direct").length,4);assert.equal(p.filter(x=>x.kind==="conceptual").length,3);
 assert.equal(p.filter(x=>x.source).length,7);assert.equal(p.find(x=>x.kind==="unknown").source,null);
 for(const x of p.filter(x=>x.source)){assert.match(x.source.sha,/^[a-f0-9]{40}$/);assert.equal(x.source.url,"https://github.com/"+x.source.repo+"/blob/"+x.source.sha+"/"+x.source.path);}
 p[0].source.sha="bad";assert.notEqual(publicContractInventory()[0].source.sha,"bad");
});
test("all fixture reports deterministic and explicitly non-authorizing; malformed scenarios refuse",()=>{
 for(const s of BRIDGE_SCENARIOS){const r=buildBridgeReport(s);assert.deepEqual(r,buildBridgeReport(s));assert.equal(r.observation.receipt_kind,"simulation_not_observation");
  for(const k of ["external_code_executed","authority_granted","repository_write_permitted","runtime_verified"])assert.equal(r[k],false);
  for(const m of r.mappings){assert.equal(m.authority_granted,false);assert.equal(m.runtime_verified,false);}
  assert.ok(r.observation.publication_ids.every(x=>x.startsWith("fixture-")));assert.equal(row(r,"PhiTrust Universal").status,"unknown");
 }
 for(const x of ["canonical\n","live",null,{},["canonical"]])assert.throws(()=>buildBridgeReport(x));
});
test("repeated publications not collapsed; known incompatible consumers held",()=>{
 const r=buildBridgeReport("repeated-run");assert.equal(new Set(r.observation.publication_ids).size,1);assert.equal(r.observation.publication_ids.length,2);
 for(const id of ["FieldAccord","SuperPhiVessel"])assert.ok(row(r,id).blockers.includes("REPEATED_RUN_ID"));
 assert.equal(row(r,"FieldDeck").status,"documented-shape-only");
 assert.ok(!row(r,"PhiBot").blockers.includes("REPEATED_RUN_ID"));assert.ok(!Object.hasOwn(row(r,"PhiBot").mapped_fields,"publication_ids"));
});
test("skipped-local and combined limitations remain visible; no sidecar fabricated",()=>{
 for(const s of ["skipped-local","combined"]){const r=buildBridgeReport(s);
 for(const id of ["FieldAccord","SuperPhiVessel","PhiBot"])assert.ok(row(r,id).blockers.includes("LOCAL_METRICS_UNAVAILABLE"));
 assert.equal(row(r,"FieldDeck").status,"documented-shape-only");}
 assert.deepEqual(row(buildBridgeReport("canonical"),"PhiBot").blockers,["SIDECAR_NOT_ISSUED"]);
 assert.equal(row(buildBridgeReport("canonical"),"PhiDissent").mapped_fields.evidence_class,"simulated");
});
test("explicit DOM export current fictional report, invalid and stale selection held",async()=>{
 class E{constructor(){this.children=[];this.dataset={};this.events={};this.disabled=false;this.value="";this.textContent="";}
 append(...v){this.children.push(...v)} replaceChildren(...v){this.children=v} addEventListener(k,f){this.events[k]=f}remove(){}click(){downloads.push(this.download)}}
 const downloads=[],blobs=[],revoked=[],nodes={"bridge-report":new E(),"bridge-scenario":new E(),"bridge-export":new E()};nodes["bridge-scenario"].value="canonical";
 const doc={getElementById:k=>nodes[k],createElement:()=>new E(),body:new E()},platform={Blob,URL:{createObjectURL:b=>{blobs.push(b);return "blob:fixture"},revokeObjectURL:u=>revoked.push(u)},setTimeout:f=>f()};
 installBridge(doc,platform);assert.equal(nodes["bridge-report"].children.length,8);
 nodes["bridge-export"].events.click();assert.equal(downloads[0],"skillpulse-r10-canonical.json");assert.deepEqual(JSON.parse(await blobs[0].text()),buildBridgeReport("canonical"));
 nodes["bridge-scenario"].value="combined";nodes["bridge-export"].events.click();assert.equal(downloads.length,1);
 nodes["bridge-scenario"].events.change();nodes["bridge-export"].events.click();assert.deepEqual(JSON.parse(await blobs[1].text()),buildBridgeReport("combined"));
 nodes["bridge-scenario"].value="live";nodes["bridge-scenario"].events.change();assert.equal(nodes["bridge-export"].disabled,true);assert.equal(nodes["bridge-report"].dataset.state,"invalid");
 nodes["bridge-export"].events.click();assert.equal(downloads.length,2);assert.equal(revoked.length,2);
});
