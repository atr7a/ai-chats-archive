import { loadManifest, loadIndex, base, type ArchiveConversation, type ArchiveManifest } from "./archive";
import { createReader } from "./reader";
import { h, icon, logo, models, modelOf, categories, t, isArabic, store, FAVORITES, RECENT } from "./ui";

export const normalize = (s: string) =>
  s.normalize("NFKC").toLowerCase()
    .replace(/[\u064B-\u065F\u0670\u0640]/g, "")
    .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه");

const LANGS: Record<string, [string, string]> = { ar: ["العربية", "Arabic"], en: ["الإنجليزية", "English"], zh: ["الصينية", "Chinese"], ru: ["الروسية", "Russian"] };
const categoryOf = (d: ArchiveConversation) => ["completed-project", "design-frontend", "research-analysis", "prompt-engineering", "programming"].find(c => d.tags?.includes(c)) ?? "programming";

export async function startApp(root: HTMLElement) {
  const view = root.dataset.view || "home";
  const locale = isArabic() ? "ar" : "en";
  const dialog = document.getElementById("reader") as HTMLDialogElement;
  const reader = createReader(dialog);
  let manifest: ArchiveManifest;
  let docs: ArchiveConversation[];
  try {
    manifest = await loadManifest();
    docs = await loadIndex(manifest.assets.index, manifest);
  } catch (error) {
    root.replaceChildren(h("div", { class: "empty glass" }, error instanceof Error ? error.message : t("تعذر تحميل الأرشيف", "Archive unavailable")));
    return;
  }
  const hay = new Map(docs.map(d => [d.id, normalize([d.title, d.summary, ...(d.tags || [])].join(" "))]));
  let visible = docs;

  const setParam = (id: string | null, push: boolean) => {
    const url = new URL(location.href);
    if (id) url.searchParams.set("id", id); else url.searchParams.delete("id");
    url.hash = "";
    history[push ? "pushState" : "replaceState"]({ id }, "", url);
  };
  let pushed = false;
  const openChat = (id: string, push = true) => {
    if (push) { setParam(id, true); pushed = true; }
    void reader.open(id, {
      manifest,
      list: visible.some(d => d.id === id) ? visible : docs,
      onChange: next => setParam(next, false),
      onClose: () => {
        if (!new URLSearchParams(location.search).has("id")) return;
        if (pushed) { pushed = false; history.back(); } else setParam(null, false);
      }
    });
  };
  addEventListener("popstate", () => {
    const id = new URLSearchParams(location.search).get("id");
    if (id) openChat(id, false); else if (dialog.open) { pushed = false; dialog.close(); }
  });

  function card(d: ArchiveConversation) {
    const category = categories[categoryOf(d)];
    return h("button", { type: "button", class: "chat-card", onclick: () => openChat(d.id), style: `--c:${category.color}` },
      h("span", { class: "card-top" }, logo(d.model), h("span", {}, modelOf(d.model).name), h("span", { class: "tag" }, icon(category.icon), isArabic() ? category.ar : category.en)),
      h("strong", { dir: "auto" }, d.title),
      h("span", { class: "summary", dir: "auto" }, d.summary),
      h("span", { class: "card-meta" },
        h("span", {}, icon("message"), String(d.message_count)),
        !!d.code_block_count && h("span", {}, icon("code"), String(d.code_block_count)),
        d.has_artifacts && h("span", {}, icon("file"), t("ملفات", "Files"))));
  }

  function grid(rows: ArchiveConversation[], limit = 24) {
    const wrap = h("div", { class: "cards" });
    let shown = 0;
    const more = h("button", { type: "button", class: "btn load-more", onclick: () => grow() }, t("عرض المزيد", "Show more"));
    const grow = () => { wrap.append(...rows.slice(shown, shown += limit).map(card)); more.hidden = shown >= rows.length; };
    grow();
    return h("div", {}, wrap, more);
  }

  const heading = (text: string, href?: string) => h("div", { class: "section-head" }, h("h2", {}, text), href && h("a", { href }, t("عرض الكل", "View all")));
  const searchUrl = (params: string) => `${base}${locale}/search/?${params}`;

  function home() {
    const counts = docs.reduce<Record<string, number>>((all, d) => ({ ...all, [d.model]: (all[d.model] || 0) + 1 }), {});
    const input = h("input", { type: "search", name: "q", dir: "auto", placeholder: t("ابحث عن مشكلة أو تقنية أو ملف…", "Search a problem, technology or file…"), "aria-label": t("بحث", "Search") });
    const hero = h("section", { class: "hero" },
      h("h1", {}, t("شاهد كيف ", "See how things were "), h("em", {}, t("بُنيت الأشياء فعلاً", "actually built"))),
      h("p", {}, t("محادثات حقيقية وعامة مع نماذج الذكاء الاصطناعي: اقرأ الأوامر، تتبّع التصحيحات، وخذ الملفات.", "Real public conversations with AI: read the prompts, follow the fixes, take the files.")),
      h("form", { class: "searchbar glass", action: searchUrl("") }, icon("search"), input, h("button", { class: "btn primary" }, t("بحث", "Search"))),
      h("div", { class: "stats" }, ...[[docs.length, t("محادثة", "conversations")], [docs.filter(d => d.has_artifacts).length, t("فيها ملفات", "with files")], [docs.reduce((n, d) => n + d.message_count, 0), t("رسالة", "messages")]]
        .map(([n, label]) => h("div", { class: "stat glass" }, h("b", {}, Number(n).toLocaleString("en")), h("span", {}, String(label))))));

    const modelGrid = h("div", {},
      h("div", { class: "models" }, ...Object.entries(models).filter(([id]) => counts[id]).map(([id, m]) =>
        h("a", { class: "model glass", href: searchUrl(`model=${id}`), style: `--c:${m.color}` }, logo(id), h("span", {}, h("strong", {}, m.name), h("small", {}, `${counts[id].toLocaleString("en")} ${t("محادثة", "chats")}`)), icon(isArabic() ? "next" : "prev")))),
      Object.keys(models).some(id => !counts[id]) && h("div", { class: "pending glass" },
        h("small", {}, t("لا توجد بعد بيانات مرخّصة لهذه النماذج", "No licensed data yet for these models")),
        h("div", {}, ...Object.entries(models).filter(([id]) => !counts[id]).map(([id, m]) => h("span", { class: "pending-model", title: m.name }, logo(id), h("span", {}, m.name))))));

    const categoryGrid = h("div", { class: "categories" }, ...Object.entries(categories).map(([id, c]) =>
      h("a", { class: "category glass", href: searchUrl(`category=${id}`), style: `--c:${c.color}` }, h("span", { class: "badge" }, icon(c.icon)), h("span", {}, h("strong", {}, isArabic() ? c.ar : c.en), h("small", {}, String(docs.filter(d => d.tags?.includes(id)).length))))));

    const recent = store.get<string[]>(RECENT, []).map(id => docs.find(d => d.id === id)).filter(Boolean) as ArchiveConversation[];
    const seen = new Set<string>();
    const featured = docs.filter(d => d.has_artifacts && d.message_count >= 6 && d.language === "en" && !seen.has(d.title) && !!seen.add(d.title)).slice(0, 9);
    root.replaceChildren(hero, heading(t("النماذج", "Models")), modelGrid, heading(t("التصنيفات", "Categories")), categoryGrid,
      ...(recent.length ? [heading(t("تابع القراءة", "Continue reading")), grid(recent.slice(0, 3))] : []),
      heading(t("مشاريع مختارة آلياً", "Picked builds"), `${base}${locale}/projects/`), grid(featured, 9));
  }

  function browse(projects: boolean) {
    const params = new URLSearchParams(location.search);
    const input = h("input", { type: "search", dir: "auto", value: params.get("q") || "", placeholder: t("ابحث في العناوين والملخصات…", "Search titles and summaries…"), "aria-label": t("بحث", "Search") });
    const state: Record<string, string> = { model: params.get("model") || "", category: params.get("category") || "", language: params.get("lang") || "", sort: "quality" };
    const select = (key: string, label: string, options: [string, string][]) => {
      const el = h("select", { "aria-label": label, class: "glass" }, ...options.map(([value, text]) => h("option", { value }, text)));
      el.value = state[key]; el.onchange = () => { state[key] = el.value; render(); };
      return el;
    };
    const present = (values: string[]) => [...new Set(values)];
    const filters = h("div", { class: "filters" },
      select("model", t("النموذج", "Model"), [["", t("كل النماذج", "All models")], ...present(docs.map(d => d.model)).map(m => [m, modelOf(m).name] as [string, string])]),
      select("category", t("التصنيف", "Category"), [["", t("كل التصنيفات", "All categories")], ...Object.entries(categories).map(([id, c]) => [id, isArabic() ? c.ar : c.en] as [string, string])]),
      select("language", t("اللغة", "Language"), [["", t("كل اللغات", "All languages")], ...present(docs.map(d => d.language || "und")).filter(l => LANGS[l]).map(l => [l, LANGS[l][isArabic() ? 0 : 1]] as [string, string])]),
      select("sort", t("الترتيب", "Sort"), [["quality", t("الأعلى جودة", "Top quality")], ["long", t("الأطول", "Longest")], ["short", t("الأقصر", "Shortest")]]));
    const count = h("p", { class: "count" });
    const results = h("div");
    function render() {
      const terms = normalize(input.value).split(/\s+/).filter(Boolean);
      visible = docs.filter(d => (!projects || d.has_artifacts) && (!state.model || d.model === state.model) && (!state.category || d.tags?.includes(state.category))
        && (!state.language || d.language === state.language) && terms.every(term => hay.get(d.id)!.includes(term)));
      if (state.sort !== "quality") visible = [...visible].sort((a, b) => (a.message_count - b.message_count) * (state.sort === "long" ? -1 : 1));
      count.textContent = t(`${visible.length} محادثة`, `${visible.length} conversations`);
      results.replaceChildren(visible.length ? grid(visible) : h("div", { class: "empty glass" }, t("لا توجد نتائج. جرّب كلمة أخرى أو أزل مرشحاً.", "No results. Try another word or remove a filter.")));
    }
    input.oninput = render;
    root.replaceChildren(h("h1", { class: "page-title" }, projects ? t("المشاريع", "Projects") : t("استكشف الأرشيف", "Explore")),
      h("div", { class: "searchbar glass" }, icon("search"), input), filters, count, results);
    render();
  }

  function collection() {
    const saved = store.get<string[]>(FAVORITES, []);
    visible = docs.filter(d => saved.includes(d.id));
    root.replaceChildren(h("h1", { class: "page-title" }, t("مجموعتي", "My collection")),
      h("p", { class: "count" }, t("محفوظة على هذا الجهاز فقط.", "Saved on this device only.")),
      visible.length ? grid(visible) : h("div", { class: "empty glass" }, icon("heart"), h("p", {}, t("اضغط القلب داخل أي محادثة لتحفظها هنا.", "Tap the heart inside any conversation to keep it here."))));
  }

  if (view === "home") home(); else if (view === "collection") collection(); else browse(view === "projects");
  const wanted = new URLSearchParams(location.search).get("id");
  if (wanted) openChat(wanted, false);
}
