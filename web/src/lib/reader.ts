import { marked } from "marked";
import DOMPurify from "dompurify";
import katex from "katex";
import "katex/dist/katex.min.css";
import { loadConversation, type ArchiveConversation, type ArchiveManifest, type ArchiveMessage } from "./archive";
import { h, icon, logo, button, modelOf, t, isArabic, store, toast, copyText, saveFile, FAVORITES, RECENT } from "./ui";

const PREVIEW_CSP = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data: blob:; font-src data:; connect-src \'none\'; object-src \'none\'; base-uri \'none\'; form-action \'none\'">';
const PAGE = 30;

export function renderMarkdown(source: string): string {
  let html = marked.parse(source, { gfm: true, breaks: false }) as string;
  // Math only outside code: "$" is ordinary syntax in shell, JS and prices.
  html = html.split(/(<pre[\s\S]*?<\/pre>|<code[\s\S]*?<\/code>)/).map((part, i) => i % 2 ? part :
    part.replace(/\$\$([\s\S]+?)\$\$/g, (_m, tex: string) => katex.renderToString(tex, { displayMode: true, throwOnError: false }))
  ).join("");
  return DOMPurify.sanitize(html, { USE_PROFILES: { html: true }, FORBID_TAGS: ["style", "form", "input"] });
}

function preview(lang: string, code: string) {
  const frame = h("iframe", { class: "preview-frame", sandbox: "allow-scripts", referrerpolicy: "no-referrer", title: t("معاينة", "Preview") });
  frame.setAttribute("sandbox", "allow-scripts");
  frame.srcdoc = PREVIEW_CSP + code;
  const box = h("dialog", { class: "sheet preview-sheet" });
  box.append(h("header", { class: "sheet-head" }, h("strong", {}, t("معاينة معزولة", "Sandboxed preview") + ` · ${lang}`), button("x", t("إغلاق", "Close"), () => box.close())), frame);
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  box.showModal();
}

let highlighter: Promise<typeof import("shiki")> | null = null;
function decorateCode(root: HTMLElement) {
  for (const node of root.querySelectorAll<HTMLElement>("pre > code")) {
    const pre = node.parentElement!;
    const code = node.textContent || "";
    const lang = [...node.classList].find(c => c.startsWith("language-"))?.slice(9) || "text";
    const tools = h("div", { class: "code-tools" },
      button("copy", t("نسخ", "Copy"), () => void copyText(code)),
      button("download", t("تنزيل", "Download"), () => saveFile(`snippet.${lang.replace(/\W/g, "") || "txt"}`, code)),
      /^(html|htm|svg)$/i.test(lang) && button("eye", t("معاينة", "Preview"), () => preview(lang, code)));
    const block = h("div", { class: "codeblock", dir: "ltr" }, h("div", { class: "code-head" }, h("span", {}, lang), tools));
    pre.replaceWith(block);
    block.append(pre);
    if (lang !== "text") {
      highlighter ??= import("shiki");
      void highlighter.then(async shiki => {
        if (!(lang in shiki.bundledLanguages)) return;
        const html = await shiki.codeToHtml(code, { lang, themes: { light: "github-light", dark: "github-dark" }, defaultColor: false });
        const holder = h("div");
        holder.innerHTML = DOMPurify.sanitize(html);
        const painted = holder.querySelector("pre");
        if (painted) pre.replaceWith(painted);
      }).catch(() => {});
    }
  }
}

function markdownExport(c: ArchiveConversation) {
  return `# ${c.title}\n\n${c.source} · ${c.license}\n${c.source_url || ""}\n\n` + c.messages.map(m => `## ${m.role}\n\n${m.content}`).join("\n\n");
}

interface Context { manifest: ArchiveManifest; list: ArchiveConversation[]; onClose: () => void; onChange: (id: string) => void; }

export function createReader(dialog: HTMLDialogElement) {
  let context: Context;
  let token = 0;
  dialog.addEventListener("close", () => context?.onClose());
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });

  function missing(message: string) {
    dialog.replaceChildren(h("div", { class: "reader-empty" }, icon("search"), h("p", {}, message),
      h("button", { type: "button", class: "btn primary", onclick: () => dialog.close() }, t("تصفّح الأرشيف", "Browse the archive"))));
  }

  async function open(id: string, next: Context) {
    context = next;
    const mine = ++token;
    if (!dialog.open) dialog.showModal();
    dialog.replaceChildren(h("div", { class: "reader-empty" }, h("span", { class: "spinner" }), h("p", {}, t("جارٍ التحميل…", "Loading…"))));
    const entry = context.list.find(d => d.id === id || d.slug === id || d.source_record_id === id);
    if (!entry) return missing(t("هذه المحادثة ليست ضمن إصدار الأرشيف الحالي.", "This conversation is not in the current archive release."));
    try {
      const full = await loadConversation(context.manifest, entry);
      if (mine === token) render({ ...entry, ...full });
    } catch (error) {
      if (mine === token) missing(error instanceof Error ? error.message : t("تعذر التحميل", "Could not load"));
    }
  }

  function render(c: ArchiveConversation) {
    const model = modelOf(c.model);
    dialog.style.setProperty("--model", model.color);
    store.set(RECENT, [c.id, ...store.get<string[]>(RECENT, []).filter(x => x !== c.id)].slice(0, 8));
    const position = context.list.findIndex(d => d.id === c.id);
    const go = (step: number) => { const d = context.list[position + step]; if (d) { context.onChange(d.id); void open(d.id, context); } };
    const shareUrl = `${location.origin}${location.pathname}?id=${encodeURIComponent(c.id)}`;

    const favorite = button("heart", t("المفضلة", "Favorite"), () => {
      const saved = store.get<string[]>(FAVORITES, []);
      const has = saved.includes(c.id);
      store.set(FAVORITES, has ? saved.filter(x => x !== c.id) : [...saved, c.id]);
      favorite.classList.toggle("on", !has);
      toast(has ? t("أزيلت من المفضلة", "Removed") : t("أضيفت إلى المفضلة", "Saved"));
    });
    favorite.classList.toggle("on", store.get<string[]>(FAVORITES, []).includes(c.id));

    const menu = h("div", { class: "menu glass", hidden: true });
    const item = (name: Parameters<typeof icon>[0], label: string, run: () => void) =>
      h("button", { type: "button", onclick: () => { menu.hidden = true; run(); } }, icon(name), label);
    const base = c.slug || c.id;
    menu.append(
      item("link", t("نسخ رابط المحادثة", "Copy link"), () => void copyText(shareUrl)),
      item("copy", t("نسخ كـ Markdown", "Copy as Markdown"), () => void copyText(markdownExport(c))),
      item("download", "Markdown", () => saveFile(`${base}.md`, markdownExport(c))),
      item("download", "TXT", () => saveFile(`${base}.txt`, c.messages.map(m => `[${m.role}]\n${m.content}`).join("\n\n"))),
      item("download", "JSON", () => saveFile(`${base}.json`, JSON.stringify(c, null, 2))),
      item("download", t("ZIP مع الملفات", "ZIP with files"), async () => {
        const { default: JSZip } = await import("jszip");
        const zip = new JSZip();
        zip.file("conversation.md", markdownExport(c));
        (c.artifacts || []).forEach((a, i) => zip.file(`files/${i + 1}-${a.filename.replace(/[\/\\]+/g, "_")}`, a.content));
        saveFile(`${base}.zip`, await zip.generateAsync({ type: "blob" }));
      }));

    const messages = h("div", { class: "thread" });
    const scroller = h("div", { class: "reader-scroll" });
    const progress = h("i", { class: "progress" });
    scroller.onscroll = () => { progress.style.inlineSize = `${100 * scroller.scrollTop / Math.max(1, scroller.scrollHeight - scroller.clientHeight)}%`; };

    let shown = 0;
    const more = h("button", { type: "button", class: "btn load-more", onclick: () => grow(shown + PAGE) });
    function grow(target: number) {
      for (; shown < Math.min(target, c.messages.length); shown++) more.before(bubble(c.messages[shown], shown));
      more.hidden = shown >= c.messages.length;
      more.textContent = t(`عرض المزيد (${c.messages.length - shown})`, `Show more (${c.messages.length - shown})`);
    }
    const jump = (i: number) => {
      grow(i + 1);
      side.classList.remove("open");
      const target = messages.querySelector(`#m${i}`);
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
    };

    function bubble(m: ArchiveMessage, i: number) {
      const role = String(m.role).toLowerCase();
      const body = h("div", { class: "md", dir: "auto" });
      body.innerHTML = renderMarkdown(m.content || "");
      for (const el of body.querySelectorAll("p,li,h1,h2,h3,h4,td,blockquote")) el.setAttribute("dir", "auto");
      for (const a of body.querySelectorAll("a")) { a.target = "_blank"; a.rel = "noopener nofollow"; }
      decorateCode(body);
      const hidden = ["thinking", "reasoning", "analysis", "tool", "function", "system"].includes(role);
      const card = h("article", { class: `msg ${role === "user" ? "user" : "bot"}`, id: `m${i}`, "data-role": role });
      const actions = h("div", { class: "msg-actions" },
        button("copy", t("نسخ الرسالة", "Copy message"), () => void copyText(m.content)),
        button("link", t("رابط الرسالة", "Message link"), () => void copyText(`${shareUrl}#m${i}`)),
        role === "user" && button("message", t("إظهار الرد", "Show reply"), () => {
          grow(i + 3);
          for (let n = card.nextElementSibling as HTMLElement | null; n?.classList.contains("msg") && n.dataset.role !== "user"; n = n.nextElementSibling as HTMLElement | null) n.classList.toggle("peek");
        }, "icon-btn reply"));
      const avatar = role === "user" ? h("span", { class: "avatar" }, icon("user")) : h("span", { class: "avatar" }, logo(c.model));
      const content = hidden
        ? h("details", {}, h("summary", {}, role === "tool" || role === "function" ? t("مخرجات الأداة", "Tool output") : t("التفكير", "Thinking")), body)
        : body;
      if (!hidden && (m.content || "").length > 2200) {
        body.classList.add("folded");
        const unfold = h("button", { type: "button", class: "btn small", onclick: () => { body.classList.remove("folded"); unfold.remove(); } }, t("عرض الرسالة كاملة", "Show full message"));
        actions.prepend(unfold);
      }
      card.append(avatar, h("div", { class: "msg-main" }, h("span", { class: "who" }, role === "user" ? t("المستخدم", "User") : model.name), content, actions));
      return card;
    }

    const questions = c.messages.map((m, i) => ({ m, i })).filter(x => x.m.role === "user");
    const files = c.artifacts || [];
    const side = h("aside", { class: "reader-side" },
      h("h3", {}, t("مسار الأسئلة", "Questions"), h("b", {}, String(questions.length))),
      h("ol", { class: "toc" }, ...questions.map(q => h("li", {}, h("button", { type: "button", dir: "auto", onclick: () => jump(q.i) }, q.m.content.replace(/```[\s\S]*?(```|$)/g, " ").replace(/\s+/g, " ").trim().slice(0, 70) || t("كود", "Code"))))),
      h("h3", {}, t("الملفات", "Files"), h("b", {}, String(files.length))),
      h("ul", { class: "files" }, ...files.slice(0, 60).map(a => h("li", {}, icon("file"), h("span", { dir: "ltr" }, a.filename),
        button("copy", t("نسخ", "Copy"), () => void copyText(a.content)),
        button("download", t("تنزيل", "Download"), () => saveFile(a.filename, a.content)),
        /^(html|htm|svg)$/i.test(a.language) && button("eye", t("معاينة", "Preview"), () => preview(a.language, a.content))))));

    const journey = button("route", t("رحلة الأوامر", "Prompt journey"), () => {
      const on = messages.classList.toggle("journey");
      journey.classList.toggle("on", on);
      journey.setAttribute("aria-pressed", String(on));
      if (on) grow(c.messages.length);
    }, "chip");

    const original = c.source_url?.startsWith("https://") && h("a", { class: "chip", href: c.source_url, target: "_blank", rel: "noopener nofollow" }, icon("external"), h("span", {}, t("الأصل", "Original")));

    messages.append(more);
    scroller.append(
      h("div", { class: "reader-title" }, h("h2", { dir: "auto" }, c.title),
        h("div", { class: "chips" }, journey, original, h("span", { class: "chip quiet" }, `${c.license || ""} · ${c.source}`))),
      messages);

    dialog.replaceChildren(
      h("header", { class: "reader-head" },
        button("x", t("إغلاق", "Close"), () => dialog.close()),
        h("div", { class: "reader-model" }, logo(c.model), h("div", {}, h("strong", {}, model.name), h("small", {}, `${c.message_count} ${t("رسالة", "messages")}`))),
        h("div", { class: "head-actions" },
          button(isArabic() ? "prev" : "next", t("السابقة", "Previous"), () => go(-1), "icon-btn nav-step"),
          button(isArabic() ? "next" : "prev", t("التالية", "Next"), () => go(1), "icon-btn nav-step"),
          favorite,
          button("panel", t("الأسئلة والملفات", "Questions and files"), () => side.classList.toggle("open"), "icon-btn side-toggle"),
          button("download", t("تصدير", "Export"), () => { menu.hidden = !menu.hidden; })),
        menu, progress),
      h("div", { class: "reader-body" }, side, scroller));
    grow(PAGE);
    const anchor = /^#m(\d+)$/.exec(location.hash);
    if (anchor) requestAnimationFrame(() => jump(Number(anchor[1])));
  }
  return { open };
}
