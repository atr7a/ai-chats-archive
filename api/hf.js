const DATASETS = {
  tca004: "TheChatArchive/TCA-004",
  tca003: "TheChatArchive/TCA-003",
  tca002: "TheChatArchive/TCA-002",
  tca001: "TheChatArchive/TCA-001",
  wildchat: "allenai/WildChat-4.8M"
};
const BASE = "https://datasets-server.huggingface.co";
module.exports = async (req, res) => {
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "public, s-maxage=300, stale-while-revalidate=900");
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return res.status(405).json({ error: "Method not allowed" });
  }
  const q = new URL(req.url, "https://local.invalid").searchParams;
  const source = q.get("source") || "tca004";
  const dataset = DATASETS[source];
  if (!dataset) return res.status(400).json({ error: "Unknown public dataset source" });
  const op = q.get("op") || "rows";
  if (!["splits", "rows", "search"].includes(op)) return res.status(400).json({ error: "Unsupported operation" });
  const url = new URL(BASE + "/" + op);
  url.searchParams.set("dataset", dataset);
  if (op !== "splits") {
    const config = q.get("config");
    const split = q.get("split") || "train";
    const offset = Number(q.get("offset") || 0);
    const length = Number(q.get("length") || 30);
    if (!config || !/^[A-Za-z0-9_.-]{1,100}$/.test(config)) return res.status(400).json({ error: "Invalid dataset config" });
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
  }
  try {
    const upstream = await fetch(url.toString(), { headers: { "User-Agent": "OpenConversationsArchive/1.0" } });
    const body = await upstream.text();
    let data;
    try { data = JSON.parse(body); } catch { data = { error: "Dataset service returned invalid JSON" }; }
    if (!upstream.ok) {
      res.setHeader("Cache-Control", "no-store");
      return res.status(upstream.status).json({ error: data.error || "Dataset service request failed", source, status: upstream.status });
    }
    return res.status(200).json(data);
  } catch (error) {
    res.setHeader("Cache-Control", "no-store");
    return res.status(502).json({ error: "Dataset service unavailable", detail: String(error && error.message || error) });
  }
};