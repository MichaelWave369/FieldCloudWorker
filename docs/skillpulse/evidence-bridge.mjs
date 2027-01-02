/** R10: pinned public contract metadata and fictional evidence projections only. */
export const BRIDGE_SCHEMA="skillpulse.cross-repository-evidence.v1";
export const BRIDGE_SCENARIOS=Object.freeze(["canonical","repeated-run","skipped-local","combined"]);
const pin=(repo,sha,path)=>({repo:"MichaelWave369/"+repo,sha,path,url:"https://github.com/MichaelWave369/"+repo+"/blob/"+sha+"/"+path});
const contracts=[
 {id:"FieldDeck",kind:"direct",source:pin("FieldDeck","bc9b73688d8725945d08f1299e5bc0e27e73e710","src/cloud-observation-model.mjs"),
   contract:"fielddeck.cloud-observation.v1 / fielddeck.cloud-history.v1",fields:["receipt_kind","task_ids","publication_ids","metrics_state"],
   prerequisites:["Exact receipt pair, freshness and GitHub run metadata correlation remain independently unverified."]},
 {id:"FieldAccord",kind:"direct",source:pin("FieldAccord","4a461b4e48e7676219ffbdf350b5372c8d392d20","fieldaccord/cloud_worker.py"),
   contract:"fa.cloud_worker_observation.v0.1",fields:["receipt_kind","task_ids","publication_ids","metrics_state"],
   prerequisites:["Exact status/history bytes, expected digest, caller run metadata and WorkIntent/WorkEvent anchors are not supplied."]},
 {id:"PhiBot",kind:"direct",source:pin("phibot","cd5c5f5c406e5788b8ad9fa34ab20aeaab4353bd","src/cloud/mission-evidence.ts"),
   contract:"phibot.cloud-mission-observation.v0.1 -> phibot.cloud-mission-review.v0.1",fields:["receipt_kind","task_ids","metrics_state"],
   prerequisites:["Real-shaped sidecar with exact source/status hashes, run linkage and expiry not issued; no history input. Integrity is not authenticated provenance."]},
 {id:"SuperPhiVessel",kind:"direct",source:pin("SuperPhiVessel","74368e67fe59faecf42d1b9b6d752e9623981e10","apps/vessie-web/src/cloud-worker-evidence.mjs"),
   contract:"superphivessel.cloud_observation.v0.1 / brainc cloud-observation shadow",fields:["receipt_kind","task_ids","publication_ids","metrics_state"],
   prerequisites:["Exact source bytes and independent run correlation remain absent; documented candidate is unwired."]},
 {id:"PhiTrust Universal",kind:"unknown",source:null,contract:null,fields:[],prerequisites:["Exact public contract unavailable; no substitute trust system inferred."]},
 {id:"Commonline",kind:"conceptual",source:pin("Commonline","7f04936c8666fb3a9c279495a5b3a13e474006c2","packages/protocol/src/index.ts"),
   contract:"p0-v.1 wire schema",fields:["receipt_kind","evidence_class"],prerequisites:["Conceptual evidence/authority separation only. No grants, acceptances, rooms or external effects."]},
 {id:"PhiStream",kind:"conceptual",source:pin("PhiStream","221ac8391e10ec95b709f98490477f51dd824dfa","docs/HARDWARE_ADVISOR.md"),
   contract:"PHISTREAM_HARDWARE_SNAPSHOT_V1 / PHISTREAM_RESIDENCY_ADVICE_V1",fields:["evidence_class"],prerequisites:["Conceptual observation/advice distinction only. No hardware query, resource allocation or placement."]},
 {id:"PhiDissent",kind:"conceptual",source:pin("PhiDissent","ccdff585268ad82539f6ade8578fa2387fcacd5c","src/phidissent/claims.py"),
   contract:"0.1.1 claim classification",fields:["evidence_class"],prerequisites:["Fictional evidence is simulated, never an actual claim insertion, consensus or admission."]}
];
function require(ok){if(!ok)throw Error("Unknown fictional bridge scenario.");}
export function publicContractInventory(){return JSON.parse(JSON.stringify(contracts));}
export function buildBridgeReport(scenario){
 require(BRIDGE_SCENARIOS.includes(scenario));
 const repeated=scenario==="repeated-run"||scenario==="combined",skipped=scenario==="skipped-local"||scenario==="combined";
 // These are NOT parseable FCW status/history receipts: fixture IDs and schema deliberately separate.
 const observation={schema:"skillpulse.bridge-fixture-observation.v1",classification:"fictional-fixture-only",
   source_contracts:["fielddeck.cloud-observation.v1","fielddeck.cloud-history.v1"],
   receipt_kind:"simulation_not_observation",evidence_class:"simulated",
   task_ids:["heartbeat","repo_layout","github_repo_metrics"],
   publication_ids:["fixture-run-a",repeated?"fixture-run-a":"fixture-run-b"],
   metrics_state:skipped?"skipped_local":"fictional_metrics_shape",authority_granted:false};
 const mappings=publicContractInventory().map(c=>{
   const blockers=[];
   if(c.kind==="direct"){
     if(repeated&&["FieldAccord","SuperPhiVessel"].includes(c.id))blockers.push("REPEATED_RUN_ID");
     if(skipped&&["FieldAccord","SuperPhiVessel","PhiBot"].includes(c.id))blockers.push("LOCAL_METRICS_UNAVAILABLE");
     if(c.id==="PhiBot")blockers.push("SIDECAR_NOT_ISSUED");
   }
   const mapped=Object.fromEntries(c.fields.map(f=>[f,observation[f]]));
   return {target:c.id,source:c.source,contract:c.contract,mapping_kind:c.kind,
     status:c.kind==="unknown"?"unknown":c.kind==="conceptual"?"conceptual-only":blockers.length?"hold":"documented-shape-only",
     blockers,prerequisites:c.prerequisites,mapped_fields:mapped,runtime_verified:false,authority_granted:false};
 });
 return {schema:BRIDGE_SCHEMA,classification:"fictional-fixture-only",scenario,observation,mappings,
   external_code_executed:false,authority_granted:false,repository_write_permitted:false,runtime_verified:false};
}
export function renderBridge(root,doc,report){
 root.replaceChildren();
 const node=(tag,txt)=>{const el=doc.createElement(tag);el.textContent=txt;return el;};
 for(const m of report.mappings){const card=doc.createElement("article");card.className="card";
   card.append(node("h2",m.target),node("strong",m.status),node("p",m.contract||"Public contract unknown"),
     node("p",m.blockers.length?"Held: "+m.blockers.join(", "):"No fixture-specific conflict identified."),
     node("p",m.prerequisites.join(" ")));
   if(m.source){const link=node("a","Pinned public contract source");link.href=m.source.url;card.append(link);}
   root.append(card);
 }
 root.dataset.state="fictional-fixture-only";
}
export function installBridge(doc,platform=globalThis){
 const root=doc.getElementById("bridge-report"),select=doc.getElementById("bridge-scenario"),button=doc.getElementById("bridge-export");
 let current=null;
 function update(){
   current=null;button.disabled=true;
   try{const report=buildBridgeReport(select.value);renderBridge(root,doc,report);current=report;button.disabled=false;}
   catch{root.replaceChildren();const p=doc.createElement("p");p.textContent="Unknown fixture; no report.";root.append(p);root.dataset.state="invalid";}
 }
 select.addEventListener("change",update);
 button.addEventListener("click",()=>{
   if(button.disabled||!current||current.scenario!==select.value)return;
   const blob=new platform.Blob([JSON.stringify(current,null,2)+"\n"],{type:"application/json"});
   const url=platform.URL.createObjectURL(blob);
   try{const a=doc.createElement("a");a.href=url;a.download="skillpulse-r10-"+current.scenario+".json";doc.body.append(a);try{a.click();}finally{a.remove();}}
   finally{platform.setTimeout(()=>platform.URL.revokeObjectURL(url),1000);}
 });
 update();return update;
}
if(typeof document!=="undefined"&&document.getElementById("bridge-report"))installBridge(document);
