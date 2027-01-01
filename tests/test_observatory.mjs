import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import {observationView,parseRegistry,parseArchiveIndex,inspectArchived,readBytes,instant,runURL,FRESH_MS} from "../docs/skillpulse/observatory.mjs";
const root=new URL("../docs/",import.meta.url);
const read=async path=>readFile(new URL(path,root),"utf8");
const digest=bytes=>createHash("sha256").update(bytes).digest("hex");
// Deterministic synthetic receipts, never the mutable production publication.
const times=["2027-01-01T00:00:00Z","2027-01-01T06:00:00Z","2027-01-01T14:01:00Z","2027-01-01T15:01:00Z"];
const rows=times.map((run_at,i)=>({schema:"fielddeck.cloud-history.v1",run_id:["1001","1002","1003","1003"][i],run_at,overall:"ok",ok_count:3,error_count:0}));
const s={schema:"fielddeck.cloud-observation.v1",receipt_kind:"observation_not_authorization",run_at:times.at(-1),run_id:"1003",trigger:"push",sha:"abcdef0",run_url:runURL("1003"),overall:"ok",results:["heartbeat","repo_layout","github_repo_metrics"].map(task=>({task,kind:"observation",status:"ok"}))};
const status=JSON.stringify(s), history=rows.map(r=>JSON.stringify(r)).join("\n"), at=instant(s.run_at);
const indexText=await read("skillpulse/archive/index.json"), index=parseArchiveIndex(indexText);
const registry=await read("skillpulse/registry.json");

test("synthetic publication history, including repeated run ID",()=>{
  const v=observationView(status,history,at+3600000);
  assert.equal(v.count,4);
  assert.equal(v.uniqueRunCount,3);
  assert.equal(v.intervals.length,3);
  const rows=history.trim().split("\n").map(JSON.parse);
  const gaps=rows.slice(1).map((r,i)=>Date.parse(r.run_at)-Date.parse(rows[i].run_at));
  assert.equal(v.meanGapMs,gaps.reduce((a,b)=>a+b,0)/gaps.length);
  assert.equal(v.maxGapMs,Math.max(...gaps));
  assert.equal(v.overEight,gaps.filter(t=>t>FRESH_MS).length);
  assert.equal(v.freshness,"WITHIN_WINDOW");
});
test("freshness and clock boundaries are visible",()=>{
  for(const [delta,state] of [[-1,"CLOCK_SKEW"],[0,"WITHIN_WINDOW"],[FRESH_MS-3600000,"NEAR_EXPIRY"],[FRESH_MS,"NEAR_EXPIRY"],[FRESH_MS+1,"STALE"]]){
    assert.equal(observationView(status,history,at+delta).freshness,state);
  }
});
test("single receipt has no interval estimate",()=>{
  const v=observationView(status,history.trim().split("\n").at(-1),at);
  assert.equal(v.meanGapMs,null);assert.equal(v.maxGapMs,null);assert.equal(v.overEight,0);
});
test("bad JSON keys, inconsistent and oversized data fail closed",()=>{
  const lines=history.trim().split("\n");
  const last=JSON.parse(lines.at(-1));
  for(const h of [JSON.stringify({...last,error_count:9}),JSON.stringify({...last,run_id:"1"}),"x".repeat(30001),lines.slice().reverse().join("\n")]){
    assert.throws(()=>observationView(status,h,at));
  }
  for(const change of [{run_id:"local"},{run_url:"https://example.com/"},{overall:s.overall==="ok"?"error":"ok"},{run_at:"2027-02-30T08:00:00Z"}]){
    assert.throws(()=>observationView(JSON.stringify({...s,...change}),history,at));
  }
  assert.throws(()=>instant("2027-02-30T08:00:00Z"));
  for(const bad of ["2027-01-01T24:00:00Z","2027-01-01T12:60:00Z","2027-01-01T12:00:60Z","0000-01-01T00:00:00Z","2027-01-01T12:00:00+24:00","2027-01-01T12:00:00+01:60"]){
    assert.throws(()=>instant(bad));
    const invalid={...s,run_at:bad};
    const replaced=JSON.stringify({...last,run_at:bad});
    assert.throws(()=>observationView(JSON.stringify(invalid),replaced,at));
  }
  assert.equal(instant("2027-01-01T23:59:59+01:30"),Date.parse("2027-01-01T22:29:59Z"));
  assert.throws(()=>runURL("../secrets"));
  assert.throws(()=>runURL("123\n"));
  assert.throws(()=>observationView(status.replace('"run_id":','"run_id":"1","run_id":'),history,at));
  assert.throws(()=>observationView(status,history.replace('"run_id":','"run_id":"1","run_id":'),at));
});
test("registered candidates are not active observations",()=>{
  const entries=parseRegistry(registry);
  assert.equal(entries.length,5);assert.equal(entries.filter(x=>x.mode==="LOCAL_PUBLIC_RECEIPTS").length,1);
  const obj=JSON.parse(registry);
  for(const bad of [
    {...obj,authority:"write"},
    {...obj,targets:[...obj.targets,obj.targets[0]]},
    {...obj,targets:obj.targets.map((x,i)=>i===1?{...x,mode:"LOCAL_PUBLIC_RECEIPTS"}:x)},
    {...obj,targets:[...obj.targets.slice(0,-1),{repository:"Other/Private",role:"CLOUD_OBSERVER",mode:"CANDIDATE_ONLY"}]}
  ]) assert.throws(()=>parseRegistry(JSON.stringify(bad)));
});
test("archive index forbids traversal, duplicate entries, bad digests and arbitrary URLs",()=>{
  assert.equal(index.length,2);
  const source=JSON.parse(indexText);
  for(const change of [{file:"../status.json"},{run_id:"../../private"},{report_sha256:"bad"},{file:"https://example.com/report"}]){
    assert.throws(()=>parseArchiveIndex(JSON.stringify({...source,entries:[{...index[0],...change},index[1]]})));
  }
  assert.throws(()=>parseArchiveIndex(JSON.stringify({...source,entries:[index[0],index[0]]})));
});
test("both real preserved report bytes verify and retain historical outcome",async()=>{
  const records=[];
  for(const e of index){
    const b=await readFile(new URL("skillpulse/archive/"+e.file,root));
    assert.equal(digest(b),e.report_sha256);
    records.push(await inspectArchived(e,b));
  }
  assert.deepEqual(records.map(x=>x.overall),["HOLD","REVIEW_ONLY"]);
  assert.deepEqual(records.map(x=>x.calls),[1,1]);
});
test("report tamper and authority inflation are refused even with a recomputed hash",async()=>{
  const e=index[1], b=await readFile(new URL("skillpulse/archive/"+e.file,root));
  await assert.rejects(inspectArchived(e,Buffer.concat([b,Buffer.from(" ")])));
  const r=JSON.parse(b);
  for(const change of [{authority_granted:true},{overall:"HOLD"},{public_get_attempts:3},{skills:r.skills.map(x=>x.skill_id==="github-relay-watch"?{...x,merge_ready:true}:x)}]){
    const fake=Buffer.from(JSON.stringify({...r,...change}));
    await assert.rejects(inspectArchived({...e,report_sha256:digest(fake)},fake));
  }
});
test("bounded fetch rejects oversize responses and requests no credentials or redirects",async()=>{
  let options;
  const get=async(p,o)=>{options=o;assert.equal(p,"./registry.json");return new Response("123456");};
  await assert.rejects(readBytes("./registry.json",5,get));
  assert.equal(options.credentials,"omit");assert.equal(options.redirect,"error");
  const bytes=await readBytes("./registry.json",6,get);
  assert.equal(new TextDecoder().decode(bytes),"123456");
});
