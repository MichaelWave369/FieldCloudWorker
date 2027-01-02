/** R11: deterministic mock labels, never an executable workflow. */
import {CATALOG,CAPABILITIES,validateCatalog} from "./catalog.mjs";
import {assessCompatibility,scenario as compatibilityScenario} from "./compatibility.mjs";
export const SIM_SCHEMA="skillpulse.simulated-orchestration.v1";
export const SIM_SCENARIOS=Object.freeze(["normal","missing-dependency","version-conflict","schema-mismatch","capability-limited","cycle","step-budget","fan-in"]);
const key=s=>s.id+"@"+s.version;
const contractKey=c=>c.schema+"@"+c.version;
const REF=/^[a-z][a-z0-9-]{0,47}@(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/;
const SEED="fixture-seed@1.0.0";
const require=ok=>{if(!ok)throw Error("Invalid fictional simulation request.");};
export function simulateCatalog(catalog,goal,supported=CAPABILITIES,maxSteps=32){
 const data=validateCatalog(catalog);
 require(typeof goal==="string"&&REF.exec(goal)?.[0]===goal&&Number.isSafeInteger(maxSteps)&&maxSteps>=0&&maxSteps<=32);
 // R09 validates the capability subset even if the requested goal is absent.
 assessCompatibility(CATALOG,key(CATALOG.skills[0]),key(CATALOG.skills[1]),supported);
 const map=new Map(data.skills.map(s=>[key(s),s])),ids=new Set(data.skills.map(s=>s.id)),issues=new Map(),seen=new Set(),visiting=new Set(),order=[],versions=new Map();
 const add=(code,subject,detail)=>issues.set(JSON.stringify([code,subject,detail]),{code,subject,detail});
 function visit(ref,parent=null){
   const d=map.get(ref),id=ref.split("@")[0];
   if(!d){add(ids.has(id)?"VERSION_CONFLICT":"MISSING_PREREQUISITE",parent||ref,ref);return;}
   if(versions.has(id)&&versions.get(id)!==ref)add("MULTIPLE_VERSIONS",id,[versions.get(id),ref].sort().join(" / "));
   else versions.set(id,ref);
   if(visiting.has(ref)){add("DEPENDENCY_CYCLE",parent||ref,ref);return;}
   if(seen.has(ref))return;
   visiting.add(ref);
   for(const cap of d.capabilities)if(!supported.includes(cap))add("CAPABILITY_UNSUPPORTED",ref,cap);
   if(d.dependencies.length>1)add("FAN_IN_UNSUPPORTED",ref,"One input contract cannot establish aggregation semantics.");
   if(!d.dependencies.length&&contractKey(d.input)!==SEED)add("SEED_CONTRACT_MISMATCH",ref,contractKey(d.input));
   for(const dep of [...d.dependencies].map(key).sort()){
     visit(dep,ref);
     if(map.has(dep)){
       // Reuse R09's exact pair contract classification, not runtime admission.
       const comparison=assessCompatibility(data,dep,ref,supported);
       for(const i of comparison.issues)if(i.code==="CONTRACT_SCHEMA_MISMATCH"||i.code==="CONTRACT_VERSION_MISMATCH")add(i.code,i.subject,i.detail);
     }
   }
   visiting.delete(ref);seen.add(ref);order.push(ref);
 }
 visit(goal);
 if(order.length>maxSteps)add("STEP_BUDGET_EXCEEDED",goal,String(order.length)+" > "+maxSteps);
 const findings=[...issues.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([,v])=>v);
 // No partial simulated output on any hold, including missing prerequisites or budget.
 const trace=[];
 if(!findings.length){
   const mocked=new Map();
   for(const ref of order){
     const d=map.get(ref),dep=d.dependencies[0];
     const input=dep?mocked.get(key(dep)):"mock:"+SEED;
     const output="mock:"+contractKey(d.output);
     trace.push({index:trace.length+1,descriptor:ref,depends_on:dep?[key(dep)]:[],input_label:input,output_label:output,outcome:"SIMULATED"});
     mocked.set(ref,output);
   }
 }
 return {schema:SIM_SCHEMA,classification:"fictional-fixture-only",goal,supported:[...supported].sort(),step_budget:maxSteps,
   candidate_count:order.length,status:findings.length?"held":"simulated",issues:findings,trace,
   authority_granted:false,live_execution:false,runtime_verified:false,executable_workflow_generated:false,model_calls:0,remote_dispatches:0};
}
export function simulateFixture(name){
 require(SIM_SCENARIOS.includes(name));
 const variant=compatibilityScenario(["missing-dependency","version-conflict","schema-mismatch","capability-limited"].includes(name)?name:"normal");
 const data=JSON.parse(JSON.stringify(variant.catalog));
 if(name==="cycle")data.skills[0].dependencies=[{id:"fixture-summary",version:"1.0.0"}];
 if(name==="fan-in")data.skills[2].dependencies.push({id:"fixture-metadata",version:"1.0.0"});
 return {scenario:name,...simulateCatalog(data,"fixture-summary@1.0.0",variant.supported,name==="step-budget"?2:3)};
}
export function renderSimulation(root,doc,result){
 root.replaceChildren();
 const node=(tag,text)=>{const x=doc.createElement(tag);x.textContent=text;return x;};
 root.append(node("h2",result.status==="held"?"HELD - no mock outcomes":"SIMULATED - no live execution"),
   node("p","Descriptor count "+result.candidate_count+" / step budget "+result.step_budget+" | Authority: none"));
 const rows=doc.createElement("ol");
 for(const step of result.trace){const li=node("li",step.descriptor+" | "+step.input_label+" -> "+step.output_label+" | "+step.outcome);rows.append(li);}
 for(const issue of result.issues)rows.append(node("li",issue.code+" | "+issue.subject+" | "+issue.detail));
 root.append(rows);root.dataset.state=result.status;
}
export function installSimulation(doc){
 const select=doc.getElementById("sim-scenario"),root=doc.getElementById("simulation");
 function update(){
   try{renderSimulation(root,doc,simulateFixture(select.value));}
   catch{root.replaceChildren();const p=doc.createElement("p");p.textContent="HELD - unknown fixture.";root.append(p);root.dataset.state="held";}
 }
 select.addEventListener("change",update);update();return update;
}
if(typeof document!=="undefined"&&document.getElementById("simulation"))installSimulation(document);
