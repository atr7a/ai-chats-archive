// Build-time cleanup applied to every published record.
const R = "[REDACTED_SECRET]";
const SAFE_EMAIL = /@(example\.(com|org|net)|test\.com|domain\.com|email\.com|users\.noreply\.github\.com)$/i;

export function redact(text) {
  return String(text ?? "")
    .replace(/\b((?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis|amqp):\/\/[^\s:\/@"'`]+:)(?!\[REDACTED)[^\s@"'`]{3,}@/gi, `$1${R}@`)
    .replace(/((?:password|passwd|pwd)["']?\s*[=:]\s*)(["'])(?!\[REDACTED)[^"'\s]{6,}/gi, `$1$2${R}`)
    .replace(/(\[REDACTED_SECRET\])[A-Za-z0-9_\-\/+=]{6,}/g, "$1")
    .replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, m =>
      SAFE_EMAIL.test(m) || /^git@|\.(png|jpe?g|svg|webp|gif)$/i.test(m) ? m : "[REDACTED_EMAIL]");
}

export function detectLanguage(text) {
  const prose = String(text).replace(/```[\s\S]*?(```|$)/g, " ").slice(0, 6000);
  const count = re => (prose.match(re) || []).length;
  const ar = count(/[\u0621-\u064A]/g), cjk = count(/[\u3040-\u30ff\u4e00-\u9fff]/g);
  const cyr = count(/[\u0400-\u04FF]/g), latin = count(/[A-Za-z]/g);
  const total = ar + cjk + cyr + latin;
  if (!total) return "und";
  if (ar / total > 0.3) return "ar";
  if (cjk / total > 0.3) return "zh";
  if (cyr / total > 0.3) return "ru";
  return count(/\b(the|and|is|to|of|you|how|this|in|for|a)\b/gi) >= 2 ? "en" : "und";
}

const clip = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);
const plain = s => s.replace(/```[\s\S]*?(```|$)/g, " ").replace(/^#+\s*/gm, "").replace(/[*_`>]/g, "");

export function describe(firstUserMessage, fallback) {
  const source = String(firstUserMessage || "");
  const task = source.match(/^#+\s*(?:Task|المهمة)\b[^\n]*\n+\s*([^\n]{8,})/im)?.[1];
  const lines = plain(source).split("\n").map(l => l.trim()).filter(l => l.length > 7);
  const code = /^(import|export|const|let|var|function|def|class|from|#include|public|private|return|\/\/|\/\*|<|\{|\$)|[;{}]$|^[\w.$]+\s*=[^=]|^\w+\(.*\)\W*$|^[\w-]+:[\w-]+=|^(if|for|while|switch)\s*\(|^\w+\s*:\s*[\d'"\[]/;
  let title = task || lines.find(l => !code.test(l) && !/^(you are\b|# ?working set|working set|[\w./-]+\.\w+:?$)/i.test(l));
  const generic = /^(implement the following|fix the following|improve the documentation|refactor!|create new files when needed)/i;
  if (title && generic.test(title)) {
    const after = source.slice(source.indexOf(title) + title.length);
    const detail = plain(after).split("\n").map(l => l.replace(/^[#*\s-]+/, "").trim()).find(l => l.length > 14 && !code.test(l) && !generic.test(l));
    if (detail) title = detail;
  }
  if (!title) {
    const file = source.match(/^([\w./-]+\.\w+):\s*$/m)?.[1];
    title = file ? `Code task: ${file}` : fallback;
  }
  title = plain(title).replace(/\s+/g, " ").trim() || fallback;
  return { title: clip(title, 110), summary: clip(lines.join(" ").replace(/\s+/g, " "), 200) };
}

export function cleanRecord(record) {
  const messages = (record.messages || []).map(m => ({ ...m, content: redact(m.content) }));
  const artifacts = (record.artifacts || []).map(a => ({ ...a, content: redact(a.content) }));
  const first = messages.find(m => m.role === "user")?.content || messages[0]?.content || "";
  const { title, summary } = describe(first, redact(record.title || "Untitled"));
  const language = detectLanguage(messages.filter(m => m.role === "user").map(m => m.content).join("\n"));
  return { ...record, messages, artifacts, title, summary, language };
}

export function indexEntry(r, shard) {
  return {
    id: r.id, slug: r.slug, shard, title: r.title, summary: r.summary, model: r.model,
    source: typeof r.source === "string" ? r.source : "", language: r.language, license: r.license,
    tags: r.tags || [], quality_score: r.quality_score, message_count: r.message_count,
    code_block_count: r.code_block_count || 0, source_record_id: r.source_record_id ?? undefined, has_artifacts: (r.artifacts || []).length > 0 || !!r.has_artifacts
  };
}
