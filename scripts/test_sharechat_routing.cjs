const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
process.env.HF_TOKEN = "ci-test-token";
const api = require("../api/hf.js");
const html = fs.readFileSync(path.join(__dirname, "../site/index.html"), "utf8");
const scriptStart = html.indexOf("<script>");
const scriptEnd = html.indexOf("</script>", scriptStart);
assert.ok(scriptStart >= 0 && scriptEnd > scriptStart, "inline application script must exist");
assert.equal(html.indexOf("<script>", scriptStart + 1), -1, "exactly one inline script");
const js = html.slice(scriptStart + 8, scriptEnd);
const apiSource = fs.readFileSync(path.join(__dirname, "../api/hf.js"), "utf8");
function extractSet(name) {
  const match = apiSource.match(new RegExp("const " + name + " = new Set\\(\\[([^\\]]*)\\]\\)"));
  assert.ok(match, "missing " + name);
  return [...match[1].matchAll(/"([^"]+)"/g)].map(item => item[1]);
}
assert.deepEqual(extractSet("OPEN_SHARECHAT_CONFIGS").sort(), ["chatgpt","claude","gemini","perplexity"].sort());
assert.deepEqual(extractSet("SHARECHAT_CONFIGS").sort(), ["grok_in_x","deepseek","kimi","qwen","copilot","manus","devv","doubao","vercel_v0","zai"].sort());
assert.deepEqual(extractSet("SHARECHAT_UNAVAILABLE_CONFIGS").sort(), ["chatgpt","claude","gemini","perplexity"].sort());
assert.ok(!js.includes('fetchLive("sharechat", "chatgpt"'), "ChatGPT must not request disabled ShareChat v2 config");
assert.ok(js.includes('fetchLive("sharechat_open", "chatgpt"') && js.includes('fetchLive("wildchat", "default"'));
for (const model of ["claude","gemini","perplexity"]) {
  const entry = js.match(new RegExp('\\{ id:"' + model + '"[^\\n]+'));
  assert.ok(entry && entry[0].includes('sourceType:"sharechat_open"'), model + " must use the open mirror");
}
const grok = js.split("\n").find(line => line.includes('{ id:"grok"'));
assert.ok(grok && grok.includes('scConfig:"grok_in_x"'));
assert.ok(!js.includes('scConfig:"grok"'));
assert.ok(js.includes('sourceKey === "sharechat_open" ? r.url'));
async function invoke(url, upstreamStatus = 200) {
  let fetchCount = 0;
  const originalFetch = global.fetch;
  global.fetch = async () => { fetchCount++; return {ok:upstreamStatus>=200&&upstreamStatus<300,status:upstreamStatus,text:async()=>JSON.stringify({rows:[],splits:[]})}; };
  const response = {statusCode:200,setHeader(){},status(code){this.statusCode=code;return this;},json(value){this.payload=value;return this;}};
  try { await api({method:"GET",url},response); } finally { global.fetch=originalFetch; }
  return {status:response.statusCode,payload:response.payload,fetchCount};
}
(async()=>{
  for(const config of ["chatgpt","claude","gemini","perplexity"]){
    const blocked=await invoke("/api/hf?source=sharechat&config="+config+"&op=rows");
    assert.equal(blocked.status,501,config+" is upstream-disabled"); assert.equal(blocked.fetchCount,0,"known 501 must not be retried");
    const open=await invoke("/api/hf?source=sharechat_open&config="+config+"&op=rows");
    assert.equal(open.status,200,config+" open mirror route"); assert.equal(open.fetchCount,1);
  }
  const bad=await invoke("/api/hf?source=sharechat&config=grok&op=rows"); assert.equal(bad.status,400); assert.equal(bad.fetchCount,0);
  const good=await invoke("/api/hf?source=sharechat&config=grok_in_x&op=rows"); assert.equal(good.status,200); assert.equal(good.fetchCount,1);
  const badOpen=await invoke("/api/hf?source=sharechat_open&config=grok&op=rows"); assert.equal(badOpen.status,400); assert.equal(badOpen.fetchCount,0);
  console.log("ShareChat routing checks passed: four known 501s covered by live open mirror; ten v2 configs retained; grok_in_x only.");
})().catch(error=>{console.error(error);process.exitCode=1;});
