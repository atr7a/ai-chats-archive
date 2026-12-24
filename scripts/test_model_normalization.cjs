const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(root, "site/index.html"), "utf8");
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length, 1, "site/index.html must contain exactly one inline script");
assert.equal(html.includes("innerHTML"), false, "conversation rendering must not use innerHTML");

const sourceStart = scripts[0][1].indexOf("  const SOURCE_LABELS =");
const sourceEnd = scripts[0][1].indexOf("\n  };", sourceStart) + 5;
const helperStart = scripts[0][1].indexOf("  function parseMetadataArray(");
const helperEnd = scripts[0][1].indexOf("\n  async function getSplits", helperStart);
const modelStart = scripts[0][1].indexOf("  const MODEL_PATTERNS =");
const modelEnd = scripts[0][1].indexOf("\n  function isTrueModelChat", modelStart);
assert.ok(sourceStart >= 0 && sourceEnd > sourceStart, "source labels block exists");
assert.ok(helperStart >= 0 && helperEnd > helperStart, "normalization helpers exist");
assert.ok(modelStart >= 0 && modelEnd > modelStart, "true-model resolver exists");

const mergeStart = scripts[0][1].indexOf("  function mergeChats(");
const mergeEnd = scripts[0][1].indexOf("\n  async function loadMoreSidebar", mergeStart);
assert.ok(mergeStart >= 0 && mergeEnd > mergeStart, "cross-page merge helper exists");
const extracted = scripts[0][1].slice(sourceStart, sourceEnd)
  + scripts[0][1].slice(helperStart, helperEnd)
  + scripts[0][1].slice(modelStart, modelEnd)
  + scripts[0][1].slice(mergeStart, mergeEnd)
  + "\nreturn { normalizeRow, groupConversationRows, mergeChats, resolveTrueModel };";
const helpers = new Function(extracted)();

function row(config, url, role, index, content, extra = {}) {
  return Object.assign({
    url,
    platform: config,
    role,
    message_index: index,
    plain_text: content,
    topic: "specific_info"
  }, extra);
}

const sharedUrl = "https://chatgpt.com/share/67770737-9244-8006-9592-8e08ab2df3ec";
const chatRows = [
  row("chatgpt", sharedUrl, "llm", 2, "Here are the words you can make."),
  row("chatgpt", sharedUrl, "user", 1, "What common words can I make from these letters?"),
  row("chatgpt", sharedUrl, "user", 1, "What common words can I make from these letters?")
].map((item, i) => helpers.normalizeRow(item, "sharechat_open", "chatgpt"));
const chats = helpers.groupConversationRows(chatRows);
assert.equal(chats.length, 1, "rows with the same share URL must become one conversation");
const chat = chats[0];
assert.equal(chat.id, "sharechat_open:chatgpt:" + sharedUrl);
assert.equal(chat.conversationId, sharedUrl, "share URL is the conversation key");
assert.equal(chat.messages.length, 2, "duplicate page rows must not duplicate messages");
assert.deepEqual(chat.messages.map(message => message.messageIndex), [1, 2]);
assert.equal(chat.title, "What common words can I make from these letters?");
assert.equal(helpers.resolveTrueModel(chat), "chatgpt");
assert.equal(chat.messages[0].role, "user");

const partialFirstPage = {
  id:"sharechat_open:chatgpt:" + sharedUrl,
  isShareChat:true,
  title:"Assistant response is not the conversation title",
  messages:[{role:"assistant",content:"An early assistant response.",messageIndex:2}]
};
const partialSecondPage = {
  id:partialFirstPage.id,
  isShareChat:true,
  messages:[{role:"user",content:"The actual first user question from page two.",messageIndex:1}]
};
const acrossPages = helpers.mergeChats([partialFirstPage],[partialSecondPage])[0];
assert.equal(acrossPages.messages.length, 2);
assert.deepEqual(acrossPages.messages.map(message => message.messageIndex), [1,2]);
assert.equal(acrossPages.title, "The actual first user question from page two.");

const claudeUrl = "https://claude.ai/share/f5fd5e73-e4fc-465f-8a8e-9421814fdc6c";
const claude = helpers.groupConversationRows([
  helpers.normalizeRow(row("claude", claudeUrl, "llm", 2, "An assistant answer."), "sharechat_open", "claude"),
  helpers.normalizeRow(row("claude", claudeUrl, "user", 1, "Explain the concept clearly."), "sharechat_open", "claude")
])[0];
assert.equal(claude.title, "Explain the concept clearly.");
assert.equal(helpers.resolveTrueModel(claude), "claude");

const geminiUrl = "https://gemini.google.com/share/f3f610bcf418";
const gemini = helpers.groupConversationRows([
  helpers.normalizeRow(row("gemini", geminiUrl, "user", 1, "Is resetting CMOS and flashing BIOS the same?", { model:"2.5 Flash" }), "sharechat_open", "gemini"),
  helpers.normalizeRow(row("gemini", geminiUrl, "llm", 2, "No, they are different.", { model:"2.5 Flash" }), "sharechat_open", "gemini")
])[0];
assert.equal(helpers.resolveTrueModel(gemini), "gemini");
assert.equal(gemini.title, "Is resetting CMOS and flashing BIOS the same?");

const withFiles = helpers.normalizeRow(row("claude", claudeUrl, "llm", 3, "Files created.", {
  attachments: '[{"displayFilename":"report.pdf","contentLength":2048}]',
  links: '["https://claude.ai/share/f5fd5e73-e4fc-465f-8a8e-9421814fdc6c"]'
}), "sharechat_open", "claude");
assert.equal(withFiles.messages[0].attachments[0].displayFilename, "report.pdf");
assert.equal(withFiles.messages[0].links[0], claudeUrl);

const conflict = helpers.normalizeRow(row("gemini", geminiUrl, "user", 1, "wrong config"), "sharechat_open", "chatgpt");
assert.equal(helpers.resolveTrueModel(conflict), "", "model/config conflicts must never be relabelled");
assert.equal(helpers.groupConversationRows([helpers.normalizeRow(row("claude", claudeUrl, "user", 1, "   "), "sharechat_open", "claude")])[0].title, "بدون عنوان");

const apiSource = fs.readFileSync(path.join(root, "api/hf.js"), "utf8");
let capturedUrl = "";
const apiModule = { exports:null };
const apiHandler = new Function("module", "fetch", "process", apiSource + "\nreturn module.exports;")(
  apiModule,
  async url => {
    capturedUrl = String(url);
    return { ok:true, status:200, text:async () => JSON.stringify({ rows:[] }) };
  },
  { env:{} }
);
function response() {
  return {
    statusCode:200,
    headers:{},
    setHeader(name, value) { this.headers[name] = value; },
    status(code) { this.statusCode = code; return this; },
    json(body) { this.body = body; return body; }
  };
}
(async () => {
  const validResponse = response();
  await apiHandler({
    method:"GET",
    url:"/?source=sharechat_open&op=conversation&config=chatgpt&cid=" + encodeURIComponent(sharedUrl)
  }, validResponse);
  assert.equal(validResponse.statusCode, 200);
  const upstream = new URL(capturedUrl);
  assert.equal(upstream.pathname, "/filter");
  assert.equal(upstream.searchParams.get("where"), '"url"=\'' + sharedUrl + "\'");
  const invalidResponse = response();
  capturedUrl = "";
  await apiHandler({
    method:"GET",
    url:"/?source=sharechat_open&op=conversation&config=chatgpt&cid=" + encodeURIComponent("https://evil.example/share/123456789012")
  }, invalidResponse);
  assert.equal(invalidResponse.statusCode, 400, "unsupported hosts must be rejected");
  assert.equal(capturedUrl, "", "invalid shared URLs must not reach Hugging Face");
  process.stdout.write("Model normalization, URL grouping, titles, attachments, strict model identity and URL-filter API checks passed.\\n");
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
