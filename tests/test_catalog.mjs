import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {CATALOG,validateCatalog,renderCatalog} from "../docs/skillpulse/catalog.mjs";
const copy=()=>JSON.parse(JSON.stringify(CATALOG));
test("fixed fictional catalog validates, freezes and round-trips deterministically",()=>{
 const a=validateCatalog(copy()),b=validateCatalog(copy());
 assert.deepEqual(a,b);assert.equal(a.skills.length,3);assert.equal(a.authority_granted,false);
 assert.ok(Object.isFrozen(a.skills[1].dependencies[0]));assert.ok(Object.isFrozen(a.skills[0].input));
 assert.equal(a.skills[1].dependencies[0].id,a.skills[0].id);
});
test("malformed, forged and extra metadata refuses",()=>{
 for(const modify of [
  x=>x.authority_granted=true,x=>x.classification="real",x=>x.schema+="\n",
  x=>x.skills[0].script="do-not-run",x=>x.skills[0].verification="approved",
  x=>x.skills[0].execution="live",x=>x.skills[0].version="01.0.0",x=>x.skills[0].id+="\n",
  x=>x.skills[0].capabilities=["run-command"],x=>x.skills[0].capabilities.push("inspect-metadata"),
  x=>x.skills[0].evidence_refs=["https://example.invalid"],x=>x.skills[0].input={schema:"a",version:"1.0.0",url:"x"},
  x=>x.skills[1].dependencies.push({...x.skills[1].dependencies[0]}),
  x=>x.skills.push({...x.skills[0]}),x=>delete x.skills[1],
  x=>x.skills[0].compatibility.runtime="cloud",x=>x.skills[0].output.version="latest",
  x=>x.skills[0].evidence_refs.push("fixture:catalog-r08"),
  x=>Object.setPrototypeOf(x.skills[0].capabilities,{}),x=>Object.defineProperty(x.skills[0],"id",{get(){throw Error("getter executed")}})
 ]){const x=copy();modify(x);assert.throws(()=>validateCatalog(x),/Invalid fictional/);}
});
test("distinct version and intentionally unresolved reference are structural descriptors",()=>{
 const x=copy();x.skills.push({...x.skills[0],version:"2.0.0"});
 x.skills[1].dependencies[0].version="9.0.0";
 assert.equal(validateCatalog(x).skills.length,4);
});
test("read-only DOM projection and invalid state, no network or invocation",()=>{
 class Element{constructor(){this.children=[];this.dataset={};this.textContent="";}
  append(...v){this.children.push(...v);}
  replaceChildren(...v){this.children=v;}
 }
 const doc={createElement:()=>new Element()},root=new Element(),old=globalThis.fetch;
 globalThis.fetch=()=>{throw Error("network prohibited")};
 try{
  renderCatalog(root,doc);assert.equal(root.dataset.state,"fixture-only");assert.equal(root.children.length,3);
  assert.ok(root.children[0].children.some(x=>x.textContent.includes("not-runtime-verified")));
  const x=copy();x.skills[0].execution="live";
  renderCatalog(root,doc,x);assert.equal(root.dataset.state,"invalid");assert.equal(root.children.length,1);
 }finally{globalThis.fetch=old;}
});
test("entry point linked from Observatory, dedicated module, no forms or network imports",async()=>{
 const html=await readFile(new URL("../docs/skillpulse/catalog.html",import.meta.url),"utf8");
 const overview=await readFile(new URL("../docs/skillpulse/index.html",import.meta.url),"utf8");
 assert.match(overview,/href=".\/catalog.html"/);assert.match(html,/src=".\/catalog.mjs"/);
 assert.doesNotMatch(html,/<form|<input|<iframe|https?:\/\//i);
});
