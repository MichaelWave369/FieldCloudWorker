/** R08: inert fictional descriptors, never an executable skill or grant. */
export const CATALOG_SCHEMA = "skillpulse.capability-catalog.v1";
export const CAPABILITIES = Object.freeze(["inspect-metadata", "compare-contracts", "summarize-evidence"]);
const ID = /^[a-z][a-z0-9-]{0,47}$/;
const VER = /^(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/;
const EVIDENCE = /^fixture:[a-z][a-z0-9-]{0,63}$/;
const fail = () => { throw Error("Invalid fictional capability catalog."); };
const req = condition => { if (!condition) fail(); };
const exact = (v, fields) => v !== null && typeof v === "object" && !Array.isArray(v)
  && Object.getPrototypeOf(v) === Object.prototype && Reflect.ownKeys(v).length === fields.length
  && fields.every(k => Object.hasOwn(v, k) && Object.getOwnPropertyDescriptor(v, k).enumerable
      && Object.hasOwn(Object.getOwnPropertyDescriptor(v, k), "value"));
const match = (v, re) => typeof v === "string" && re.exec(v)?.[0] === v;
const list = (v, min, max) => Array.isArray(v) && Object.getPrototypeOf(v) === Array.prototype && v.length >= min && v.length <= max
  && Reflect.ownKeys(v).length === v.length + 1
  && Array.from({length:v.length},(_,i)=>Object.hasOwn(v,i) &&
      Object.hasOwn(Object.getOwnPropertyDescriptor(v,i),"value")).every(Boolean);
function unique(values) { req(new Set(values).size === values.length); }
function versionRef(v, field) {
  req(exact(v,[field,"version"]) && match(v[field],ID) && match(v.version,VER));
  return Object.freeze({[field]:v[field],version:v.version});
}
const key = v => v.id+"@"+v.version;
const freezeList = values => Object.freeze(values);
export function validateCatalog(value) {
  req(exact(value,["schema","classification","authority_granted","skills"]));
  req(value.schema===CATALOG_SCHEMA && value.classification==="fictional-fixture-only" &&
      value.authority_granted===false && list(value.skills,1,32));
  const skills=value.skills.map(s=>{
    req(exact(s,["id","version","capabilities","input","output","dependencies","compatibility","execution","verification","evidence_refs"]));
    req(match(s.id,ID)&&match(s.version,VER));
    req(list(s.capabilities,1,CAPABILITIES.length)&&s.capabilities.every(c=>CAPABILITIES.includes(c)));
    unique(s.capabilities);
    req(list(s.dependencies,0,8));
    const deps=s.dependencies.map(x=>versionRef(x,"id")); unique(deps.map(key));
    req(exact(s.compatibility,["runtime","contract_policy"]) &&
      s.compatibility.runtime==="offline-fixture" && s.compatibility.contract_policy==="exact-version");
    req(s.execution==="descriptor-only" && s.verification==="not-runtime-verified");
    req(list(s.evidence_refs,1,8)&&s.evidence_refs.every(x=>match(x,EVIDENCE))); unique(s.evidence_refs);
    return Object.freeze({id:s.id,version:s.version,capabilities:freezeList([...s.capabilities]),
      input:versionRef(s.input,"schema"),output:versionRef(s.output,"schema"),dependencies:freezeList(deps),
      compatibility:Object.freeze({runtime:s.compatibility.runtime,contract_policy:s.compatibility.contract_policy}),
      execution:s.execution,verification:s.verification,evidence_refs:freezeList([...s.evidence_refs])});
  });
  unique(skills.map(key));
  return Object.freeze({schema:CATALOG_SCHEMA,classification:"fictional-fixture-only",
    authority_granted:false,skills:freezeList(skills)});
}
const descriptor=(id,capability,input,output,dependencies=[])=>({id,version:"1.0.0",capabilities:[capability],
  input:{schema:input,version:"1.0.0"},output:{schema:output,version:"1.0.0"},dependencies,
  compatibility:{runtime:"offline-fixture",contract_policy:"exact-version"},
  execution:"descriptor-only",verification:"not-runtime-verified",evidence_refs:["fixture:catalog-r08"]});
export const CATALOG = validateCatalog({schema:CATALOG_SCHEMA,classification:"fictional-fixture-only",
  authority_granted:false,skills:[
    descriptor("fixture-metadata","inspect-metadata","fixture-seed","fixture-metadata"),
    descriptor("fixture-compare","compare-contracts","fixture-metadata","fixture-comparison",[{id:"fixture-metadata",version:"1.0.0"}]),
    descriptor("fixture-summary","summarize-evidence","fixture-comparison","fixture-report",[{id:"fixture-compare",version:"1.0.0"}])
  ]});
export function renderCatalog(root, doc, catalog=CATALOG) {
  root.replaceChildren();
  try {
    const valid=validateCatalog(catalog);
    const node=(tag,text)=>{const el=doc.createElement(tag);el.textContent=text;return el;};
    for(const s of valid.skills){
      const article=doc.createElement("article");article.className="card";
      article.append(node("h2",key(s)),node("p","Fictional descriptor | "+s.verification),
        node("p","Capabilities: "+s.capabilities.join(", ")),
        node("p","Input: "+s.input.schema+"@"+s.input.version+" | Output: "+s.output.schema+"@"+s.output.version),
        node("p","Dependencies: "+(s.dependencies.map(key).join(", ")||"none")),
        node("p","Compatibility: offline fixture / exact version"),
        node("p","Execution: "+s.execution+" | Evidence: "+s.evidence_refs.join(", ")));
      root.append(article);
    }
    root.dataset.state="fixture-only";
  } catch {
    root.replaceChildren();
    const p=doc.createElement("p");p.textContent="Invalid catalog. No descriptors available.";
    root.append(p);root.dataset.state="invalid";
  }
}
if (typeof document!=="undefined" && document.getElementById("catalog")) renderCatalog(document.getElementById("catalog"),document);
