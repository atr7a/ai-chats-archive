const DATASETS = {
  tca004: "TheChatArchive/TCA-004",
  tca003: "TheChatArchive/TCA-003",
  tca002: "TheChatArchive/TCA-002",
  tca001: "TheChatArchive/TCA-001",
  wildchat: "allenai/WildChat-4.8M",
  sharechat: "sharechat-corpus/ShareChat",
  sharechat_open: "anoynsharechat/sharechat"
};
const OPEN_SHARECHAT_CONFIGS = new Set(["chatgpt","claude","gemini","perplexity"]);
const SHARECHAT_CONFIGS = new Set(["grok_in_x","deepseek","kimi","qwen","copilot","manus","devv","doubao","vercel_v0","zai"]);
const SHARECHAT_UNAVAILABLE_CONFIGS = new Set(["chatgpt","claude","gemini","perplexity"]);
// Future Parquet path: if the Viewer remains blocked, resolve the dataset files via /parquet or the Hub tree API, stream only the required byte ranges, and decode rows with a separately tested Parquet reader. Never replace unavailable rows with synthetic data.
const BASE = "https://datasets-server.huggingface.co";
module.exports = async (req, res) => {
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method !== "GET") { res.setHeader("Allow", "GET"); return res.status(405).json({ error: "Method not allowed" }); }
  const q = new URL(req.url, "https://local.invalid").searchParams;
  const source = q.get("source") || "tca004";
  const dataset = DATASETS[source];
  if (!dataset) return res.status(400).json({ error: "Unknown dataset source" });
  const gated = source === "sharechat";
  const token = process.env.HF_TOKEN;
  const requestedConfig = q.get("config") || "";
  if (source === "sharechat_open" && requestedConfig && !OPEN_SHARECHAT_CONFIGS.has(requestedConfig)) return res.status(400).json({ error: "Unknown public ShareChat model configuration", source, config: requestedConfig });
  if (gated && SHARECHAT_UNAVAILABLE_CONFIGS.has(requestedConfig)) {
    res.setHeader("Cache-Control", "public, max-age=300, s-maxage=300");
    return res.status(501).json({ error: "This ShareChat v2 config is upstream-disabled (HTTP 501); use the matching anoynsharechat/sharechat config instead.", source, config: requestedConfig, status: 501 });
  }
  if (gated && !token) return res.status(503).json({ error: "ShareChat v2 requires HF_TOKEN in Vercel project environment." });
  res.setHeader("Cache-Control", gated ? "private, no-store" : "public, s-maxage=300, stale-while-revalidate=900");
  const op = q.get("op") || "rows";
  if (!["splits", "rows", "search", "conversation"].includes(op)) return res.status(400).json({ error: "Unsupported operation" });
  const url = new URL(BASE + (op === "conversation" ? "/filter" : "/" + op));
  url.searchParams.set("dataset", dataset);
  if (op !== "splits") {
    const config = q.get("config");
    const split = q.get("split") || "train";
    const offset = Number(q.get("offset") || 0);
    const length = Number(q.get("length") || (op === "conversation" ? 100 : 30));
    if (!config || !/^[A-Za-z0-9_.-]{1,100}$/.test(config)) return res.status(400).json({ error: "Invalid dataset config" });
    if (gated && !SHARECHAT_CONFIGS.has(config)) return res.status(400).json({ error: "Unknown ShareChat platform configuration" });
    if (!/^[A-Za-z0-9_-]{1,50}$/.test(split)) return res.status(400).json({ error: "Invalid split" });
    if (!Number.isSafeInteger(offset) || offset < 0 || offset > 10000000) return res.status(400).json({ error: "Invalid offset" });
    if (!Number.isSafeInteger(length) || length < 1 || length > 100) return res.status(400).json({ error: "length must be between 1 and 100" });
    url.searchParams.set("config", config);
    url.searchParams.set("split", split);
    url.searchParams.set("offset", String(offset));
    url.searchParams.set("length", String(length));
    if (op === "search") {
      const query = (q.get("query") || "").trim();
      if (query.length < 2 || query.length > 200) return res.status(400).json({ error: "Search query must be 2–200 characters" });
      url.searchParams.set("query", query);
    }
    if (op === "conversation") {
      const cid = q.get("cid") || "";
      if (source === "sharechat_open") {
        if (cid.length < 12 || cid.length > 2048 || cid.includes("'") || cid.includes('"') || cid.includes("\\") || cid.includes("\n") || cid.includes("\r")) {
          return res.status(400).json({ error: "Invalid shared conversation URL" });
        }
        let sharedUrl;
        try { sharedUrl = new URL(cid); } catch (error) {
          return res.status(400).json({ error: "Invalid shared conversation URL" });
        }
        const allowedHosts = ["chatgpt.com","claude.ai","gemini.google.com","perplexity.ai","grok.com","x.com"];
        const allowedHost = allowedHosts.some(host => sharedUrl.hostname === host || sharedUrl.hostname.endsWith("." + host));
        if (sharedUrl.protocol !== "https:" || !allowedHost) {
          return res.status(400).json({ error: "Unsupported shared conversation URL host" });
        }
        url.searchParams.set("where", '"url"=' + "'" + sharedUrl.toString() + "'");
      } else {
        if (!/^[A-Za-z0-9._:-]{1,200}$/.test(cid)) return res.status(400).json({ error: "Invalid conversation id" });
        url.searchParams.set("where", '"conversation_id"=' + "'" + cid + "'");
      }
    }
  }
  try {
    const headers = { "User-Agent": "OpenConversationsArchive/1.0" };
    if (gated) headers.Authorization = "Bearer " + token;
    let upstream;
    let data = {};
    for (let attempt = 0; attempt < 3; attempt++) {
      upstream = await fetch(url.toString(), { headers });
      const body = await upstream.text();
      try { data = JSON.parse(body); } catch { data = { error: "Dataset service returned invalid JSON" }; }
      const indexPending = op === "conversation" && upstream.status === 503 && /index is loading/i.test(String(data.error || ""));
      if (upstream.ok || !indexPending || attempt === 2) break;
      await new Promise(resolve => setTimeout(resolve, 650 * (attempt + 1)));
    }
    if (!upstream.ok) { res.setHeader("Cache-Control", "no-store"); return res.status(upstream.status).json({ error: data.error || "Dataset service request failed", source, status: upstream.status }); }
    return res.status(200).json(data);
  } catch (error) {
    res.setHeader("Cache-Control", "no-store");
    return res.status(502).json({ error: "Dataset service unavailable", detail: String(error && error.message || error) });
  }
};