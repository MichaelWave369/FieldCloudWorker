/** Deterministic event/DOM contract test; not a real browser/layout renderer. */
import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createHash} from "node:crypto";

class Element {
  constructor(tag="div"){this.tag=tag;this.children=[];this.events=new Map();
    this.style={};this.disabled=false;this.value="";this._text="";}
  set textContent(v){this._text=String(v);this.children=[];}
  get textContent(){return this._text+this.children.map(x=>x.textContent).join("");}
  append(...nodes){for(const x of nodes){this.children.push(x);x.parent=this;}}
  replaceChildren(...nodes){this.textContent="";this.append(...nodes);}
  addEventListener(name,fn){this.events.set(name,fn);}
  async dispatch(name){return this.events.get(name)?.();}
  click(){if(this.download)this.onDownload?.(this);else return this.dispatch("click");}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this);}
}
const at="2027-01-01T07:00:00Z";
const id="1002";
const status=JSON.stringify({schema:"fielddeck.cloud-observation.v1",receipt_kind:"observation_not_authorization",
  run_at:at,run_id:id,trigger:"push",sha:"abcdef0",run_url:"https://github.com/MichaelWave369/FieldCloudWorker/actions/runs/"+id,
  overall:"error",results:["heartbeat","repo_layout","github_repo_metrics"].map((task,i)=>
    ({task,kind:"observation",status:i===2?"error":"ok",opaque:"NEVER_EXPORT"}))});
const history=[
  {schema:"fielddeck.cloud-history.v1",run_id:id,run_at:"2027-01-01T06:00:00Z",overall:"ok",ok_count:3,error_count:0},
  {schema:"fielddeck.cloud-history.v1",run_id:id,run_at:at,overall:"error",ok_count:2,error_count:1}
].map(x=>JSON.stringify(x)).join("\n")+"\n";
const root=new URL("../docs/",import.meta.url);
const digest=s=>createHash("sha256").update(s).digest("hex");
// Bound elapsed time, not scheduler-dependent event-loop turn counts.
const waitFor=async (predicate, timeoutMs=2000)=>{
  const deadline=performance.now()+timeoutMs;
  while(performance.now()<deadline){
    if(predicate())return;
    await new Promise(r=>setTimeout(r,5));
  }
  assert.ok(predicate(),"DOM condition did not settle");
};
test("readiness helper still refuses a permanently false condition",async()=>{
  await assert.rejects(waitFor(()=>false,25),/DOM condition did not settle/);
});
test("Evidence Desk events: validated display/filter, local export, failure and refresh race",async()=>{
  const html=await readFile(new URL("skillpulse/index.html",root),"utf8");
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);
  const nodes=new Map(ids.map(id=>[id,new Element()]));
  const get=id=>{assert.ok(nodes.has(id),"Missing HTML id "+id);return nodes.get(id);};
  get("publication-filter").value="all";get("publication-filter").disabled=true;
  get("export-evidence").disabled=true;
  const calls=[];let mode="good",oldResolve,firstPending=false,downloaded=[],blob;
  const prior={document:globalThis.document,fetch:globalThis.fetch,setInterval:globalThis.setInterval,
    create:URL.createObjectURL,revoke:URL.revokeObjectURL};
  globalThis.document={getElementById:get,body:new Element("body"),createElement:tag=>{
    const node=new Element(tag);node.onDownload=a=>downloaded.push({name:a.download,blob});return node;}};
  globalThis.setInterval=()=>0;
  URL.createObjectURL=b=>{blob=b;return "blob:fixture";};URL.revokeObjectURL=()=>{};
  globalThis.fetch=async(path,options)=>{
    calls.push({path,options});
    assert.equal(options.credentials,"omit");
    assert.equal(options.redirect,"error");
    if(path==="../status.json"){
      if(mode==="invalid")return new Response("not-json");
      if(mode==="race"&&!firstPending){
        firstPending=true;return new Promise(r=>{oldResolve=r;});
      }
      return new Response(status);
    }
    if(path==="../history.jsonl")return new Response(history);
    // Existing registry/archive load only from their fixed local fixture files.
    assert.ok(path==="./registry.json"||/^\.\/archive\/(index\.json|run-[0-9]+\.json)$/.test(path));
    // Deliberately delayed local fixture read: event-loop turns are not elapsed time.
    await new Promise(resolve=>setTimeout(resolve,75));
    return new Response(await readFile(new URL("skillpulse/"+path.slice(2),root)));
  };
  try{
    await import("../docs/skillpulse/observatory.mjs");
    await waitFor(()=>!get("export-evidence").disabled&&get("archives").children.length===2&&get("fleet").children.length===5);
    assert.equal(get("publication-list").children.length,2);
    assert.deepEqual(get("publication-list").children.map(x=>x.children[1].textContent),["Observed error","Observed OK"]);
    assert.equal(get("latest-tasks").children.length,3);
    get("publication-filter").value="error";await get("publication-filter").dispatch("change");
    assert.equal(get("publication-list").children.length,1);
    assert.equal(get("publication-count").textContent,"1 of 2 retained publications");
    const before=calls.length;
    await get("export-evidence").dispatch("click");
    assert.equal(downloaded.length,1);
    assert.equal(downloaded[0].name,"skillpulse-observation-1002.json");
    const packet=JSON.parse(await downloaded[0].blob.text());
    // A filtered display exports the full bounded receipt set, not a partial view.
    assert.equal(packet.retained_history.rows.length,2);
    assert.deepEqual(packet.source_files.map(x=>x.sha256),[digest(status),digest(history)]);
    assert.equal(packet.authority_granted,false);assert.ok(!JSON.stringify(packet).includes("NEVER_EXPORT"));
    assert.equal(calls.length,before,"Local download must not fetch or post");
    mode="invalid";await get("refresh").dispatch("click");
    assert.equal(get("export-evidence").disabled,true);
    assert.equal(get("publication-list").children.length,0);
    await get("export-evidence").dispatch("click");assert.equal(downloaded.length,1);
    mode="race";get("publication-filter").value="all";
    const older=get("refresh").dispatch("click");
    await waitFor(()=>firstPending);
    assert.equal(get("export-evidence").disabled,true);
    const newer=get("refresh").dispatch("click");
    await newer;assert.equal(get("export-evidence").disabled,false);
    oldResolve(new Response("bad earlier response"));await older;
    assert.equal(get("export-evidence").disabled,false);
    assert.equal(get("publication-list").children.length,2);
    // Export hashes may still be pending while a new display refreshes.
    // Refuse to download the superseded packet.
    mode="good";
    const subtle=globalThis.crypto.subtle, originalDigest=subtle.digest;
    let releaseDigest;
    const heldHash=new Promise(r=>{releaseDigest=r;});
    subtle.digest=async function(...args){await heldHash;return originalDigest.apply(this,args);};
    try{
      const pendingExport=get("export-evidence").dispatch("click");
      assert.equal(get("export-evidence").disabled,true);
      await get("refresh").dispatch("click");
      assert.equal(get("export-evidence").disabled,true);
      releaseDigest();await pendingExport;
      assert.equal(downloaded.length,1,"Superseded packet must not download");
      assert.equal(get("export-evidence").disabled,false);
    }finally{subtle.digest=originalDigest;releaseDigest();}
  }finally{
    globalThis.document=prior.document;globalThis.fetch=prior.fetch;globalThis.setInterval=prior.setInterval;
    URL.createObjectURL=prior.create;URL.revokeObjectURL=prior.revoke;
  }
});
