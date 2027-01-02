/** R12: historical offline assessment. No approval or runtime activation. */
import {CATALOG} from "./catalog.mjs";
import {assessCompatibility,scenario,SCENARIOS} from "./compatibility.mjs";
import {buildBridgeReport,BRIDGE_SCENARIOS} from "./evidence-bridge.mjs";
import {simulateFixture,SIM_SCENARIOS} from "./orchestration.mjs";
const REPO="https://github.com/MichaelWave369/FieldCloudWorker";
export const READINESS_SCHEMA="skillpulse.supervised-pilot-readiness.v1";
const architecture=[
 ["Existing observation lane","GitHub observation workflow -> fixed public status/history/mission -> Fleet Observatory. Existing permission boundaries unchanged."],
 ["Existing trust lane","R04-R06 offline enrollment, identity and key ceremony/revocation validators. Evidence and supplied pins are not independently current authorization."],
 ["R08","Inert fictional capability catalog; descriptors are not installed skills."],
 ["R09","Pure exact-version and dependency comparisons; incompatible and unknown explicit."],
 ["R10","Pinned public contract source map; fictional local evidence export, no external parser invocation."],
 ["R11","Bounded descriptor rehearsal; mock labels only, held cases trace-empty."],
 ["R12","Read-only historical assessment, no route from assessment to runtime."],
 ["Future pilot","Separate human approval, fresh independent qualification, explicit controls; not connected."]
];
const entry=(rung,pr,candidate,merged,prCi,mainCi,detail)=>({rung,pr,pr_url:REPO+"/pull/"+pr,candidate,merged,pr_ci:prCi,main_ci:mainCi,hosted_python_tests:113,review:"independent-exact-head-pass",scope:"offline-only",detail});
const ledger=[
 entry("R08",11,"40f29a0e9bd300806355c5a3dcb47a99a5eaa22f","e0279af82e1bc562ebc88c14c879d471eff900d7",53226219316,53226320129,"5 new Node cases, 56 independent refusals, 3 live assets."),
 entry("R09",12,"3a26fa3baee3b22cc401cef4b0f6cc4613a1c07f","c43c4520c20e886e98be694db5dbe1109974f317",53226741643,53226841815,"PR passed; first main FAILED R07 DOM readiness, publication skipped. Independent 36,864 graph cases + 19 adversarial; see repair."),
 entry("R09 repair",13,"a0db197ef9b744195c532530f71705cd8d430348","801f1956241ed0bd1ae6ca189dd490273a75e709",53227208055,53227293402,"Test-only repair, preserved delay repro and all predicates; 27 Node cases, 16 repeated DOM checks, 4 live assets."),
 entry("R10",14,"6fb4f157a7717264d1b2926508e8c8e5d53b68f7","966d74b58d2a48012fde1ba741b7386e49fa80cc",53227705125,53227835132,"7 public source pins, 40 independent mapping/fresh-copy groups, 16 invalid refusals; 32 Node cases, 3 live assets."),
 entry("R11",15,"9310eafe4a74d24b75a0724a0de5dcda79c05e98","a771671a469f4ea45ec7196304b304b975ef8d9b",53228306502,53228407851,"49,152 independent graph/budget/capability cases + 21 adversarial; 38 Node cases, 3 live assets.")
].map(x=>({...x,pr_ci_url:REPO+"/actions/runs/"+x.pr_ci,main_ci_url:REPO+"/actions/runs/"+x.main_ci,
 pr_ci_result:"success",main_ci_result:x.rung==="R09"?"failure":"success",
 publication_result:x.rung==="R09"?"skipped-pending-repair":"verified-at-rung-close"}));
const risks=[
 ["RISK-01","Unverified real skill identities, licenses, inputs and dependencies","Select one public skill and qualify its exact version and provenance independently."],
 ["RISK-02","FieldAccord and SuperPhiVessel reject repeated run IDs / skipped-local metrics","Resolve versioned contract discrepancies with each owner; retain negatives."],
 ["RISK-03","PhiBot sidecar not issued; real status integrity and run linkage not qualified","Review a separately authorized, provenance-correct receipt; no fabricated sidecar."],
 ["RISK-04","PhiTrust Universal exact public contract unknown; Commonline, PhiStream and PhiDissent mappings conceptual","Resolve exact public contracts and adapter scope before any integration."],
 ["RISK-05","R06 supplied owner/snapshot/head pins do not prove independently current authority or continuous custody","Prove current external anchors, revocation, anti-replay, custody and independent verification before real enrollment."],
 ["RISK-06","Windows exact local Python suite retains baseline symlink privilege failure and 42 environment skips","Linux hosted tests passed without skips; independently qualify target OS without changing permissions."],
 ["RISK-07","Public Actions observations and receipts do not establish continuous availability or authenticated provenance","Verify observation freshness, source identity and limits; retain failed checks and no uptime claim."],
 ["RISK-08","No live resource, privacy, execution or cleanup proof","Qualify bounded target environment, resource floors, limits, containment, stop and cleanup with human supervision."]
];
const checklist=[
 ["G01","Human selects one exact skill, version, contract and purpose; approves explicit scope."],
 ["G02","Independent provenance, rights, source digest and current owner identity/authority anchors verified."],
 ["G03","Trust/revocation and replay refusal tested against current anchors; no implicit grant from evidence."],
 ["G04","Input/output semantics and selected adapter compatibility qualified, including negative cases."],
 ["G05","Offline threat model, data minimization, no credential disclosure, approved resource/time/response caps."],
 ["G06","Separate one-use human authorization, supervised start, stop/rollback and verified cleanup; no automatic continuation."],
 ["G07","Independent exact candidate review, required CI and target runtime proof; record every failure."],
 ["G08","Separate owner decision for live pilot after all prior gates; no production or other-repo activation."]
];
export function buildReadiness(){
 const source="fixture-metadata@1.0.0",target="fixture-compare@1.0.0";
 const compatibility=SCENARIOS.map(name=>{const f=scenario(name),r=assessCompatibility(f.catalog,source,target,f.supported);return {scenario:name,status:r.status,codes:r.issues.map(x=>x.code)};});
 const bridge=BRIDGE_SCENARIOS.map(name=>({scenario:name,targets:buildBridgeReport(name).mappings.map(m=>({target:m.target,status:m.status,blockers:m.blockers}))}));
 const simulations=SIM_SCENARIOS.map(name=>{const r=simulateFixture(name);return {scenario:name,status:r.status,trace_count:r.trace.length,codes:r.issues.map(x=>x.code)};});
 return {schema:READINESS_SCHEMA,classification:"offline-historical-assessment",baseline:"692d71f75674e73d9285fb3283a900a54af5e3c0",
  readiness:"LIVE_PILOT_HELD",authority_granted:false,pilot_authorized:false,production_authorized:false,live_execution:false,
  architecture:architecture.map(([component,boundary])=>({component,boundary})),
  inventory:CATALOG.skills.map(s=>({id:s.id,version:s.version,capabilities:[...s.capabilities],input:{...s.input},output:{...s.output},dependencies:s.dependencies.map(x=>({...x})),verification:s.verification})),
  compatibility,bridge,simulations,ledger:ledger.map(x=>({...x})),
  risks:risks.map(([id,issue,required_evidence])=>({id,issue,required_evidence,status:"open"})),
  human_approval_checklist:checklist.map(([id,criterion])=>({id,criterion,status:"not-qualified"})),
  limitations:["No real keys, private skills or enrollment; no external consumers invoked; no real model/remote dispatch or executable workflow.",
    "Ledger is historical evidence through R11. R12 release/test result must be verified separately, not self-attested here.",
    "Proposed future pilot criteria require fresh owner approval. All gates remain held; the assessment cannot enable them."]};
}
export function renderReadiness(root,doc){
 const report=buildReadiness();
 root.replaceChildren();
 const node=(tag,text)=>{const el=doc.createElement(tag);el.textContent=text;return el;};
 function section(title,lines){
   const s=doc.createElement("section");s.className="panel";s.append(node("h2",title));
   const list=doc.createElement("ul");for(const x of lines)list.append(node("li",x));s.append(list);root.append(s);return s;
 }
 section("Architecture map",report.architecture.map(x=>x.component+" | "+x.boundary));
 section("Capability inventory",report.inventory.map(x=>x.id+"@"+x.version+" | "+x.capabilities.join(", ")+" | "+x.input.schema+"@"+x.input.version+" -> "+x.output.schema+"@"+x.output.version+" | "+x.verification));
 section("Compatibility matrix",report.compatibility.map(x=>x.scenario+": "+x.status+" "+x.codes.join(", ")));
 section("Cross-repository matrix",report.bridge.flatMap(s=>s.targets.map(x=>s.scenario+" / "+x.target+": "+x.status+" "+x.blockers.join(", "))));
 section("Simulated rehearsal matrix",report.simulations.map(x=>x.scenario+": "+x.status+" | "+x.trace_count+" mock rows | "+x.codes.join(", ")));
 const l=section("Verification ledger (historical)",[]);
 for(const x of report.ledger){const p=node("p",x.rung+" | "+x.detail+" | PR "+x.pr_ci_result+" | main "+x.main_ci_result+" | "+x.publication_result+" ");
   for(const [label,url] of [["PR #"+x.pr,x.pr_url],["PR CI",x.pr_ci_url],["Main CI",x.main_ci_url]]){const a=node("a",label+" ");a.href=url;p.append(a);}
   l.append(p);}
 section("Outstanding risks and uncertainty",report.risks.map(x=>x.id+" | "+x.issue+" | Required: "+x.required_evidence));
 section("Proposed pilot acceptance / human checklist",report.human_approval_checklist.map(x=>x.id+" | NOT QUALIFIED | "+x.criterion));
 section("Limitations",report.limitations);
 root.dataset.state=report.readiness;
}
if(typeof document!=="undefined"&&document.getElementById("readiness-report"))renderReadiness(document.getElementById("readiness-report"),document);
