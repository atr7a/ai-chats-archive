import { loadManifest, loadIndex, base, type ArchiveConversation } from "./archive";

export const normalize = (s: string) =>
  s.normalize("NFKC").toLowerCase()
    .replace(/[\u064B-\u065F\u0670\u0640]/g, "")
    .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه");

export function evidence(d: ArchiveConversation, ar: boolean): string {
  if (d.has_artifacts) return ar ? "فيه ملفات" : "Has files";
  if (d.code_block_count) return ar ? "فيه كود" : "Has code";
  return ar ? "نقاش" : "Discussion";
}

export function card(d: ArchiveConversation, locale: string): HTMLAnchorElement {
  const ar = locale === "ar";
  const a = document.createElement("a");
  a.className = "surface card";
  a.href = `${base}${locale}/read/?id=${encodeURIComponent(d.id)}`;
  const add = (tag: string, text: string, cls = "") => {
    const el = document.createElement(tag);
    el.textContent = text; el.className = cls; el.dir = "auto";
    a.append(el);
  };
  add("strong", d.title);
  add("p", d.summary, "muted clamp");
  add("small", [evidence(d, ar), d.model, d.language === "und" ? "" : d.language, `${d.message_count} ${ar ? "رسالة" : "messages"}`].filter(Boolean).join(" · "), "muted");
  return a;
}

interface ListOptions { projects?: boolean; limit?: number; input?: HTMLInputElement | null; only?: string[]; }

export async function mountList(host: HTMLElement, options: ListOptions = {}) {
  const locale = document.documentElement.lang === "ar" ? "ar" : "en";
  const ar = locale === "ar";
  const note = (text: string) => {
    const p = document.createElement("p");
    p.className = "status"; p.textContent = text;
    return p;
  };
  try {
    const manifest = await loadManifest();
    let docs = await loadIndex(manifest.assets.index, manifest);
    if (options.projects) docs = docs.filter(d => d.has_artifacts && d.quality_score >= 70);
    if (options.only) docs = docs.filter(d => options.only!.includes(d.id));
    const haystack = docs.map(d => normalize([d.title, d.summary, d.model, ...(d.tags || [])].join(" ")));
    const page = options.limit ?? 30;
    let shown = page;
    const render = () => {
      const terms = normalize(options.input?.value.trim() || "").split(/\s+/).filter(Boolean);
      const rows = docs.filter((_, i) => terms.every(t => haystack[i].includes(t)));
      host.replaceChildren();
      if (options.input) host.append(note(ar ? `${rows.length} نتيجة (البحث في العنوان والملخص والوسوم)` : `${rows.length} results (searches titles, summaries and tags)`));
      for (const d of rows.slice(0, shown)) host.append(card(d, locale));
      if (!rows.length) host.append(note(ar ? "لا توجد محادثات." : "No conversations."));
      if (!options.limit && rows.length > shown) {
        const more = document.createElement("button");
        more.className = "btn"; more.type = "button";
        more.textContent = ar ? "عرض المزيد" : "Show more";
        more.onclick = () => { shown += page; render(); };
        host.append(more);
      }
    };
    options.input?.addEventListener("input", () => { shown = page; render(); });
    render();
  } catch (error) {
    host.replaceChildren(note(error instanceof Error ? error.message : "Archive unavailable."));
  }
}
