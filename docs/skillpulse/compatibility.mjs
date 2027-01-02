/** R09: compare inert descriptor contracts, not runtime capability. */
import {CATALOG,CAPABILITIES,validateCatalog} from "./catalog.mjs";
export const REPORT_SCHEMA="skillpulse.compatibility-report.v1";
const REF=/^[a-z][a-z0-9-]{0,47}@(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/;
const key=s=>s.id+"@"+s.version;
const match=v=>typeof v==="string"&&REF.exec(v)?.[0]===v;
const issueText=Object.freeze({
 "SKILL_UNKNOWN":"Descriptor absent from the catalog.",
 "SKILL_VERSION_CONFLICT":"Requested descriptor version absent; another version exists.",
 "DEPENDENCY_MISSING":"Required descriptor absent from the catalog.",
 "DEPENDENCY_VERSION_CONFLICT":"Dependency version unavailable.",
 "DEPENDENCY_CYCLE":"Dependency chain contains a cycle.",
 "MULTIPLE_VERSIONS":"Selected closure requires multiple versions of one identifier.",
 "CAPABILITY_UNSUPPORTED":"Declared capability absent from the fictional environment.",
 "CONTRACT_SCHEMA_MISMATCH":"Source output and target input schema differ.",
 "CONTRACT_VERSION_MISMATCH":"Source output and target input version differ."
});
const unknown=new Set(["SKILL_UNKNOWN","DEPENDENCY_MISSING"]);
function require(ok){if(!ok)throw Error("Invalid compatibility request.");}
export function assessCompatibility(catalog,source,target,supported=CAPABILITIES){
 const valid=validateCatalog(catalog);
 require(match(source)&&match(target)&&Array.isArray(supported)&&Object.getPrototypeOf(supported)===Array.prototype&&
   supported.length<=CAPABILITIES.length&&Reflect.ownKeys(supported).length===supported.length+1&&
   Array.from({length:supported.length},(_,i)=>Object.hasOwn(supported,i)&&Object.hasOwn(Object.getOwnPropertyDescriptor(supported,i),"value")).every(Boolean)&&
   supported.every(x=>CAPABILITIES.includes(x))&&new Set(supported).size===supported.length);
 const map=new Map(valid.skills.map(s=>[key(s),s])),ids=new Set(valid.skills.map(s=>s.id));
 const issues=new Map(),versions=new Map(),seen=new Set(),visiting=new Set();
 const add=(code,subject,detail)=>{
   const v={code,subject,detail,message:issueText[code]};issues.set(JSON.stringify([code,subject,detail]),v);
 };
 function visit(ref,parent=null){
   const skill=map.get(ref),id=ref.split("@")[0];
   if(!skill){add(ids.has(id)?(parent?"DEPENDENCY_VERSION_CONFLICT":"SKILL_VERSION_CONFLICT"):(parent?"DEPENDENCY_MISSING":"SKILL_UNKNOWN"),parent||ref,ref);return;}
   if(versions.has(id)&&versions.get(id)!==ref)add("MULTIPLE_VERSIONS",id,[versions.get(id),ref].sort().join(" / "));
   else versions.set(id,ref);
   if(visiting.has(ref)){add("DEPENDENCY_CYCLE",parent||ref,ref);return;}
   if(seen.has(ref))return;
   visiting.add(ref);
   for(const cap of skill.capabilities)if(!supported.includes(cap))add("CAPABILITY_UNSUPPORTED",ref,cap);
   for(const dep of [...skill.dependencies].sort((a,b)=>key(a)<key(b)?-1:key(a)>key(b)?1:0))visit(key(dep),ref);
   visiting.delete(ref);seen.add(ref);
 }
 visit(source);visit(target);
 const a=map.get(source),b=map.get(target);
 if(a&&b){
   if(a.output.schema!==b.input.schema)add("CONTRACT_SCHEMA_MISMATCH",source,target);
   if(a.output.version!==b.input.version)add("CONTRACT_VERSION_MISMATCH",source,target);
 }
 const result=[...issues.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([,v])=>v);
 const status=result.some(x=>!unknown.has(x.code))?"incompatible":result.length?"unknown":"fixture-compatible";
 return {schema:REPORT_SCHEMA,classification:"fictional-fixture-only",authority_granted:false,runtime_verified:false,
   source,target,supported:[...supported].sort(),inspected:[...seen].sort(),status,issues:result};
}
export const SCENARIOS=Object.freeze(["normal","missing-dependency","version-conflict","schema-mismatch","capability-limited"]);
export function scenario(name){
 require(SCENARIOS.includes(name));const data=JSON.parse(JSON.stringify(CATALOG));
 if(name==="missing-dependency")data.skills[1].dependencies=[{id:"fixture-absent",version:"1.0.0"}];
 if(name==="version-conflict")data.skills[1].dependencies[0].version="9.0.0";
 if(name==="schema-mismatch")data.skills[1].input.schema="fixture-unrelated";
 return {catalog:validateCatalog(data),supported:name==="capability-limited"?["inspect-metadata"]:[...CAPABILITIES]};
}
export function renderCompatibility(root,doc,report){
 root.replaceChildren();
 const node=(tag,text)=>{const el=doc.createElement(tag);el.textContent=text;return el;};
 root.append(node("h2",report.status),node("p",report.source+" -> "+report.target),
   node("p","Fictional assessment only. No runtime verification or authority."));
 const list=doc.createElement("ul");
 for(const issue of report.issues)list.append(node("li",issue.code+" | "+issue.subject+" | "+issue.detail+" | "+issue.message));
 if(!report.issues.length)list.append(node("li","Descriptor checks agree in the fictional environment."));
 root.append(list);
 root.dataset.state=report.status;
}
export function installCompatibility(doc){
 const root=doc.getElementById("compatibility-report"),source=doc.getElementById("source"),target=doc.getElementById("target"),caseSelect=doc.getElementById("scenario");
 function choices(el,selected){
   el.replaceChildren();
   for(const d of CATALOG.skills){const opt=doc.createElement("option");opt.value=key(d);opt.textContent=key(d);el.append(opt);}
   el.value=selected;
 }
 choices(source,key(CATALOG.skills[0]));choices(target,key(CATALOG.skills[1]));
 function update(){
   try{const {catalog,supported}=scenario(caseSelect.value);renderCompatibility(root,doc,assessCompatibility(catalog,source.value,target.value,supported));}
   catch{root.replaceChildren();const p=doc.createElement("p");p.textContent="Unknown: invalid assessment input.";root.append(p);root.dataset.state="unknown";}
 }
 for(const element of [source,target,caseSelect])element.addEventListener("change",update);
 update();return update;
}
if(typeof document!=="undefined"&&document.getElementById("compatibility-report"))installCompatibility(document);
