/** Read-only view: public historical evidence is never action authority. */
export const REPO = "MichaelWave369/FieldCloudWorker";
export const FRESH_MS = 8 * 60 * 60 * 1000;
export const EXPECTED_MS = 6 * 60 * 60 * 1000;
const MAX_HISTORY = 30;
const MAX_ARCHIVE = 30;
const MAX_TARGETS = 5;
const ID = /^[1-9][0-9]{0,18}$/;
const SHA256 = /^[a-f0-9]{64}$/;
const SHA40 = /^[a-f0-9]{40}$/;
const TASKS = ["heartbeat", "repo_layout", "github_repo_metrics"];
const SKILLS = {
  "drift-compass-lite": ["BASELINE_BYTES_MATCH", "REVIEW_REQUIRED"],
  "github-relay-watch": ["UNCONFIRMED", "HOLD", "CORRELATED_REVIEW_ONLY"],
  "continuity-ark-sentinel": ["SNAPSHOT_CONSISTENT", "HOLD"]
};
const TARGETS = new Map([
  [REPO, "CLOUD_OBSERVER"],
  ["MichaelWave369/FieldDeck", "OBSERVATION_DISPLAY"],
  ["MichaelWave369/FieldAccord", "GOVERNANCE_REVIEW"],
  ["MichaelWave369/PhiBot", "SCOUT_EVIDENCE"],
  ["MichaelWave369/SuperPhiVessel", "EVIDENCE_CONSUMER"]
]);

function require(ok) { if (!ok) throw Error("Evidence invalid or unavailable"); }
function obj(v) { return v !== null && typeof v === "object" && !Array.isArray(v); }
function keys(v, fields) { return obj(v) && Object.keys(v).sort().join("|") === [...fields].sort().join("|"); }
function number(v, min, max) { return Number.isSafeInteger(v) && v >= min && v <= max; }
function matches(v, re) { return typeof v === "string" && re.exec(v)?.[0] === v; }
export function instant(value) {
  require(typeof value === "string" && value.length <= 40);
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-](\d{2}):(\d{2}))$/.exec(value);
  require(match && match[0]===value);
  const [, year, month, day, hour, minute, second, offsetHour, offsetMinute] = match.map(Number);
  require(year >= 1 && hour <= 23 && minute <= 59 && second <= 59 &&
    (Number.isNaN(offsetHour) || (offsetHour <= 23 && offsetMinute <= 59)));
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  require(month >= 1 && month <= 12 && day >= 1 &&
    day <= [31,leap?29:28,31,30,31,30,31,31,30,31,30,31][month-1]);
  const ms = Date.parse(value);
  require(Number.isFinite(ms));
  return ms;
}
export function runURL(id) { require(matches(id, ID)); return "https://github.com/" + REPO + "/actions/runs/" + id; }
function strictJSON(text) {
  const data=JSON.parse(text);
  // JSON.parse accepts repeated object keys. Scan valid JSON tokens to refuse
  // those, including escaped spellings of the same key; no evaluated code.
  const tokens=text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null/g) || [];
  let i=0;
  function value(depth){
    require(depth<=64 && i<tokens.length);
    const token=tokens[i++];
    if(token==="{"){
      const seen=new Set();
      if(tokens[i]!=="}")for(;;){
        const key=JSON.parse(tokens[i++]);
        require(typeof key==="string" && !seen.has(key));
        seen.add(key);require(tokens[i++]===":");value(depth+1);
        if(tokens[i]!==",")break;
        i++;
      }
      require(tokens[i++]==="}");
    }else if(token==="["){
      if(tokens[i]!=="]")for(;;){
        value(depth+1);
        if(tokens[i]!==",")break;
        i++;
      }
      require(tokens[i++]==="]");
    }
  }
  value(0);require(i===tokens.length);
  return data;
}
function parseBounded(text, limit) {
  require(typeof text === "string" && new TextEncoder().encode(text).length <= limit && text.length > 0);
  return strictJSON(text);
}

export function observationView(statusText, historyText, now = Date.now()) {
  const s = parseBounded(statusText, 30000);
  require(keys(s, ["schema","receipt_kind","run_at","run_id","trigger","sha","run_url","overall","results"]));
  require(s.schema === "fielddeck.cloud-observation.v1" && s.receipt_kind === "observation_not_authorization" &&
    matches(s.run_id, ID) && s.run_url === runURL(s.run_id) &&
    ["schedule","push","workflow_dispatch"].includes(s.trigger) &&
    matches(s.sha, /^[a-f0-9]{7}$/) && ["ok","error"].includes(s.overall) &&
    Array.isArray(s.results) && s.results.length === TASKS.length);
  const at = instant(s.run_at);
  require(Number.isFinite(now));
  const seenTasks = new Set();
  let errors = 0;
  for (const task of s.results) {
    require(obj(task) && TASKS.includes(task.task) && !seenTasks.has(task.task) &&
      task.kind === "observation" && ["ok","error"].includes(task.status));
    seenTasks.add(task.task);
    errors += task.status === "error" ? 1 : 0;
  }
  require(s.overall === (errors ? "error" : "ok"));
  require(typeof historyText === "string" && new TextEncoder().encode(historyText).length <= 30000);
  const rows = historyText.trim().split("\n");
  require(rows.length >= 1 && rows.length <= MAX_HISTORY);
  // Publications, not distinct workflow runs. GitHub reruns retain run_id.
  const records = rows.map(line => {
    const row = strictJSON(line);
    require(keys(row, ["schema","run_id","run_at","overall","ok_count","error_count"]) &&
      row.schema === "fielddeck.cloud-history.v1" && matches(row.run_id, ID) &&
      number(row.ok_count,0,3) && number(row.error_count,0,3) &&
      row.ok_count + row.error_count === 3 && row.overall === (row.error_count ? "error" : "ok"));
    return {...row, at: instant(row.run_at)};
  });
  const last = records.at(-1);
  require(last.run_id === s.run_id && last.run_at === s.run_at && last.overall === s.overall && last.error_count === errors);
  const intervals = records.slice(1).map((r, i) => {
    const gap = r.at - records[i].at;
    require(gap >= 0);
    return {ms: gap, end: r.run_at, run_id: r.run_id};
  });
  const gapValues = intervals.map(i => i.ms);
  const age = now - at;
  const freshness = age < 0 ? "CLOCK_SKEW" : age > FRESH_MS ? "STALE" :
    age >= FRESH_MS - 3600000 ? "NEAR_EXPIRY" : "WITHIN_WINDOW";
  return {
    runId: s.run_id, runAt: s.run_at, trigger: s.trigger, outcome: s.overall,
    ageMs: age, freshness, remainingMs: Math.max(0,FRESH_MS-age),
    count: records.length, uniqueRunCount: new Set(records.map(r=>r.run_id)).size, okCount: records.filter(r=>r.overall==="ok").length,
    errorCount: records.filter(r=>r.overall==="error").length,
    meanGapMs: intervals.length ? gapValues.reduce((a,b)=>a+b,0)/intervals.length : null,
    maxGapMs: intervals.length ? Math.max(...gapValues) : null,
    overEight: intervals.filter(i=>i.ms>FRESH_MS).length,
    intervals
  };
}

export function parseRegistry(text) {
  const data = parseBounded(text, 10000);
  require(keys(data, ["schema","authority","targets"]) && data.schema === "skillpulse.fleet-registry.v0.1" &&
    data.authority === "none" && Array.isArray(data.targets) &&
    data.targets.length >= 1 && data.targets.length <= MAX_TARGETS);
  const seen = new Set();
  for (const t of data.targets) {
    require(keys(t, ["repository","role","mode"]) && TARGETS.get(t.repository) === t.role && !seen.has(t.repository) &&
      t.mode === (t.repository === REPO ? "LOCAL_PUBLIC_RECEIPTS" : "CANDIDATE_ONLY"));
    seen.add(t.repository);
  }
  require(seen.has(REPO));
  return data.targets;
}

export function parseArchiveIndex(text) {
  const d = parseBounded(text, 25000);
  require(keys(d, ["schema","source_repository","entries"]) && d.schema==="skillpulse.archive.v0.1" &&
    d.source_repository===REPO && Array.isArray(d.entries) && d.entries.length>=1 && d.entries.length<=MAX_ARCHIVE);
  const seen = new Set(), artifacts = new Set();
  for (const e of d.entries) {
    require(keys(e, ["run_id","artifact_id","workflow_head_sha","artifact_sha256","report_sha256","file"]) &&
      matches(e.run_id,ID) && matches(e.artifact_id,ID) && !seen.has(e.run_id) && !artifacts.has(e.artifact_id) &&
      matches(e.workflow_head_sha,SHA40) && matches(e.artifact_sha256,SHA256) && matches(e.report_sha256,SHA256) &&
      e.file === "run-"+e.run_id+".json");
    seen.add(e.run_id); artifacts.add(e.artifact_id);
  }
  return d.entries;
}

export async function inspectArchived(entry, bytes) {
  require(bytes instanceof Uint8Array && bytes.length>0 && bytes.length<=20000 && globalThis.crypto?.subtle);
  const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(b=>b.toString(16).padStart(2,"0")).join("");
  require(hash === entry.report_sha256);
  const r = parseBounded(new TextDecoder("utf-8",{fatal:true}).decode(bytes), 20000);
  require(obj(r) && ["skillpulse.review.v0.1","skillpulse.review.v0.2"].includes(r.schema) &&
    r.source_repository === REPO && r.execution_class === "FIXED_DETERMINISTIC_SKILL_PROJECTIONS" &&
    ["HOLD","REVIEW_ONLY"].includes(r.overall) && typeof r.live_correlation_requested==="boolean" &&
    number(r.public_get_attempts,0,r.schema.endsWith("v0.1")?1:2));
  for (const field of ["authority_granted","repository_write_permitted","model_inference_executed","memory_admitted"])
    require(r[field]===false);
  instant(r.reviewed_at);
  require(Array.isArray(r.skills) && r.skills.length===3);
  const seen = new Set();
  const list = r.skills.map(skill=>{
    require(obj(skill) && Object.hasOwn(SKILLS,skill.skill_id) && !seen.has(skill.skill_id) &&
      SKILLS[skill.skill_id].includes(skill.disposition));
    seen.add(skill.skill_id);
    return {id:skill.skill_id,disposition:skill.disposition};
  });
  const all = list.every(s=>["BASELINE_BYTES_MATCH","CORRELATED_REVIEW_ONLY","SNAPSHOT_CONSISTENT"].includes(s.disposition));
  require(r.overall === (all ? "REVIEW_ONLY" : "HOLD"));
  const relay = r.skills.find(s=>s.skill_id==="github-relay-watch");
  require(relay.merge_ready===false && relay.pr_reviews_inspected===false);
  if (relay.disposition==="CORRELATED_REVIEW_ONLY")
    require(relay.run_metadata_correlated===true && r.live_correlation_requested===true && r.public_get_attempts>=1);
  return {runId:entry.run_id, filename:entry.file, reviewedAt:r.reviewed_at, schema:r.schema,
    overall:r.overall, calls:r.public_get_attempts, skills:list, reportSha:hash};
}

export async function readBytes(path, limit, fetcher=fetch) {
  const response = await fetcher(path,{cache:"no-store",credentials:"omit",redirect:"error"});
  require(response.ok && response.body);
  const reader = response.body.getReader(), parts = [];
  let total=0;
  try {
    for (;;) {
      const {done,value}=await reader.read();
      if (done) break;
      total+=value.byteLength;
      require(total<=limit);
      parts.push(value);
    }
  } finally { await reader.cancel().catch(()=>{}); reader.releaseLock(); }
  require(total>0);
  const bytes=new Uint8Array(total); let offset=0;
  for(const part of parts){bytes.set(part,offset);offset+=part.byteLength;}
  return bytes;
}
const readText=async(path,limit)=>new TextDecoder("utf-8",{fatal:true}).decode(await readBytes(path,limit));

const labels={
  "drift-compass-lite":"Drift Compass Lite", "github-relay-watch":"ΦGitHub Relay Watch",
  "continuity-ark-sentinel":"Continuity Ark Sentinel",
  "BASELINE_BYTES_MATCH":"Baseline bytes match", "REVIEW_REQUIRED":"Review required",
  "CORRELATED_REVIEW_ONLY":"Correlated · review only", "SNAPSHOT_CONSISTENT":"Snapshot consistent",
  "HOLD":"HOLD", "UNCONFIRMED":"UNCONFIRMED",
  "WITHIN_WINDOW":"Within window", "NEAR_EXPIRY":"Near expiry", "STALE":"Stale", "CLOCK_SKEW":"Clock skew",
  "CLOUD_OBSERVER":"Cloud observer", "OBSERVATION_DISPLAY":"Observation display",
  "GOVERNANCE_REVIEW":"Governance review", "SCOUT_EVIDENCE":"Scout evidence", "EVIDENCE_CONSUMER":"Evidence consumer"
};
function duration(ms){
  if(ms===null)return "—";
  const seconds=Math.round(Math.abs(ms)/1000), h=Math.floor(seconds/3600), m=Math.floor(seconds%3600/60), s=seconds%60;
  return ((ms<0?"−":"")+(h?h+"h ":"")+(m?m+"m ":"")+(h||m?"":s+"s")).trim();
}
function utc(value){return new Date(instant(value)).toISOString().replace("T"," ").replace(/\.\d{3}Z$/," UTC");}
function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}
function link(label,href){const a=el("a",label);a.href=href;return a;}
function set(id,text){document.getElementById(id).textContent=text;}
function panelError(id){set(id,"Unavailable or invalid evidence. No result inferred.");}

function renderObservation(view) {
  const freshness=document.getElementById("freshness");
  freshness.textContent=labels[view.freshness];
  freshness.className=view.freshness==="WITHIN_WINDOW"?"metric-value fine":"metric-value warn";
  set("age",duration(view.ageMs));set("mean",duration(view.meanGapMs));set("long",view.overEight+" / "+view.intervals.length);
  set("max-gap",duration(view.maxGapMs));
  set("fresh-note",view.ageMs<0?"Browser clock appears before receipt time.":view.freshness==="STALE"?"Eight-hour window exceeded.":duration(view.remainingMs)+" remaining in eight-hour window.");
  const meta=document.getElementById("observation-meta");
  meta.replaceChildren(el("span",utc(view.runAt)+" · "+view.trigger+" · "+view.outcome.toUpperCase()+" · "+view.okCount+"/"+view.count+" healthy publications · "+view.uniqueRunCount+" distinct run IDs"),link("Source run",runURL(view.runId)));
  const chart=document.getElementById("gap-chart");
  chart.replaceChildren();
  if(!view.intervals.length){chart.append(el("p","One receipt only; no interval can be calculated.","muted"));return;}
  const max=Math.max(FRESH_MS,view.maxGapMs);
  for(const gap of view.intervals.slice(-15).reverse()){
    const row=el("div",undefined,"gap-row"), track=el("div",undefined,"gap-track"), fill=el("div",undefined,gap.ms>FRESH_MS?"gap-fill late":"gap-fill"), marker=el("div",undefined,"gap-marker");
    fill.style.width=Math.min(100,100*gap.ms/max)+"%";
    marker.style.left=100*FRESH_MS/max+"%";
    track.append(fill,marker);
    row.append(el("span",utc(gap.end).slice(5,16),"gap-time"),track,el("span",duration(gap.ms),"gap-value"));
    chart.append(row);
  }
}
async function loadArchive(){
  const entries=parseArchiveIndex(await readText("./archive/index.json",25000));
  const records=await Promise.all(entries.map(async e=>inspectArchived(e,await readBytes("./archive/"+e.file,20000))));
  const container=document.getElementById("archives");
  records.sort((a,b)=>instant(b.reviewedAt)-instant(a.reviewedAt));
  container.replaceChildren();
  for(const r of records){
    const card=el("article",undefined,"archive-card"), head=el("div",undefined,"archive-head");
    const title=r.runId==="53122727344"?"R01 · First Flight":r.runId==="53177544099"?"R02 · Second Flight":"Skill review · "+r.schema.split(".").at(-1);
    head.append(el("h3",title),el("span",r.overall,r.overall==="REVIEW_ONLY"?"pill fine":"pill warn"));
    card.append(head,el("p",utc(r.reviewedAt)+" · "+r.calls+" GET attempts","muted"));
    for(const s of r.skills){
      const line=el("div",undefined,"skill-line");
      line.append(el("span",labels[s.id]),el("span",labels[s.disposition],["HOLD","UNCONFIRMED","REVIEW_REQUIRED"].includes(s.disposition)?"warn":"fine"));
      card.append(line);
    }
    const links=el("div",undefined,"archive-links");
    links.append(link("Actions run",runURL(r.runId)),link("Exact JSON receipt","./archive/"+r.filename));
    card.append(el("p","Report SHA-256 matched · historical snapshot only","small muted"),links);
    container.append(card);
  }
}
async function loadFleet(){
  const entries=parseRegistry(await readText("./registry.json",10000));
  const list=document.getElementById("fleet");
  list.replaceChildren();
  for(const target of entries){
    const row=el("div",undefined,"fleet-row"), info=el("div");
    info.append(link(target.repository.split("/")[1],"https://github.com/"+target.repository),el("div",labels[target.role],"small muted"));
    row.append(info,el("span",target.mode==="LOCAL_PUBLIC_RECEIPTS"?"Local receipts":"Candidate only",target.mode==="LOCAL_PUBLIC_RECEIPTS"?"pill fine":"pill neutral"));
    list.append(row);
  }
}
let cachedObservation=null;
function renderCached(){
  if(cachedObservation)renderObservation(observationView(...cachedObservation));
}
async function loadObservation(){
  cachedObservation=null;
  try{
    const [status,history]=await Promise.all([readText("../status.json",30000),readText("../history.jsonl",30000)]);
    const view=observationView(status,history);
    cachedObservation=[status,history];
    renderObservation(view);
  }catch{
    for(const id of ["freshness","age","mean","long","max-gap"])set(id,"—");
    set("fresh-note","No current observation established.");
    panelError("observation-meta");panelError("gap-chart");
  }
}
if(typeof document!=="undefined"){
  document.getElementById("refresh").addEventListener("click",loadObservation);
  setInterval(renderCached,60000);
  Promise.allSettled([loadObservation(),loadArchive().catch(()=>panelError("archives")),loadFleet().catch(()=>panelError("fleet"))]);
}
