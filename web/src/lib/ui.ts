import search from "lucide-static/icons/search.svg?raw";
import home from "lucide-static/icons/house.svg?raw";
import layers from "lucide-static/icons/layers.svg?raw";
import heart from "lucide-static/icons/heart.svg?raw";
import sun from "lucide-static/icons/sun.svg?raw";
import moon from "lucide-static/icons/moon.svg?raw";
import settings from "lucide-static/icons/settings.svg?raw";
import x from "lucide-static/icons/x.svg?raw";
import copy from "lucide-static/icons/copy.svg?raw";
import check from "lucide-static/icons/check.svg?raw";
import link from "lucide-static/icons/link.svg?raw";
import download from "lucide-static/icons/download.svg?raw";
import eye from "lucide-static/icons/eye.svg?raw";
import route from "lucide-static/icons/route.svg?raw";
import panel from "lucide-static/icons/panel-right.svg?raw";
import prev from "lucide-static/icons/chevron-right.svg?raw";
import next from "lucide-static/icons/chevron-left.svg?raw";
import file from "lucide-static/icons/file-code-2.svg?raw";
import code from "lucide-static/icons/code-xml.svg?raw";
import message from "lucide-static/icons/message-circle.svg?raw";
import external from "lucide-static/icons/external-link.svg?raw";
import user from "lucide-static/icons/user-round.svg?raw";
import palette from "lucide-static/icons/palette.svg?raw";
import chart from "lucide-static/icons/chart-column.svg?raw";
import wand from "lucide-static/icons/wand-sparkles.svg?raw";
import box from "lucide-static/icons/box.svg?raw";
import openai from "@lobehub/icons-static-svg/icons/openai.svg?raw";
import claude from "@lobehub/icons-static-svg/icons/claude-color.svg?raw";
import gemini from "@lobehub/icons-static-svg/icons/gemini-color.svg?raw";
import deepseek from "@lobehub/icons-static-svg/icons/deepseek-color.svg?raw";
import qwen from "@lobehub/icons-static-svg/icons/qwen-color.svg?raw";
import grok from "@lobehub/icons-static-svg/icons/grok.svg?raw";
import perplexity from "@lobehub/icons-static-svg/icons/perplexity-color.svg?raw";

export const icons = { search, home, layers, heart, sun, moon, settings, x, copy, check, link, download, eye, route, panel, prev, next, file, code, message, external, user, palette, chart, wand, box };
export type IconName = keyof typeof icons;

export const models: Record<string, { name: string; logo: string; color: string }> = {
  chatgpt: { name: "ChatGPT", logo: openai, color: "#10a37f" },
  claude: { name: "Claude", logo: claude, color: "#d97757" },
  gemini: { name: "Gemini", logo: gemini, color: "#4285f4" },
  deepseek: { name: "DeepSeek", logo: deepseek, color: "#4d6bfe" },
  qwen: { name: "Qwen", logo: qwen, color: "#7c5cff" },
  grok: { name: "Grok", logo: grok, color: "#8b8f98" },
  perplexity: { name: "Perplexity", logo: perplexity, color: "#22b8cd" }
};
export const modelOf = (id: string) => models[id] ?? { name: id, logo: box, color: "#7c8cff" };

export const categories: Record<string, { ar: string; en: string; icon: IconName; color: string }> = {
  "programming": { ar: "برمجة", en: "Programming", icon: "code", color: "#6366f1" },
  "design-frontend": { ar: "واجهات وتصميم", en: "Frontend & design", icon: "palette", color: "#ec4899" },
  "research-analysis": { ar: "بحث وتحليل", en: "Research", icon: "chart", color: "#14b8a6" },
  "prompt-engineering": { ar: "هندسة الأوامر", en: "Prompting", icon: "wand", color: "#f59e0b" },
  "completed-project": { ar: "مشاريع موسّعة", en: "Larger builds", icon: "layers", color: "#8b5cf6" }
};

export const isArabic = () => document.documentElement.lang === "ar";
export const t = (ar: string, en: string) => (isArabic() ? ar : en);

type Props = Record<string, unknown>;
/** Tiny element builder. Strings become text nodes, never HTML. */
export function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Props = {}, ...children: (Node | string | false | null | undefined)[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") el.className = String(value);
    else if (key.startsWith("on")) (el as any)[key] = value;
    else el.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children) if (child || child === "") el.append(child);
  return el;
}
/** Only for the bundled, trusted SVG strings above. */
export function icon(name: IconName): HTMLSpanElement {
  const span = h("span", { class: "icon", "aria-hidden": "true" });
  span.innerHTML = icons[name];
  return span;
}
export function logo(model: string): HTMLSpanElement {
  const m = modelOf(model);
  const span = h("span", { class: "logo", "aria-hidden": "true", style: `--c:${m.color}` });
  span.innerHTML = m.logo;
  return span;
}
export function button(name: IconName, label: string, onclick: (e: MouseEvent) => void, cls = "icon-btn") {
  return h("button", { type: "button", class: cls, title: label, "aria-label": label, onclick }, icon(name), cls.includes("icon-btn") ? "" : h("span", {}, label));
}

export const store = {
  get<T>(key: string, fallback: T): T {
    try { return JSON.parse(localStorage.getItem(key) || "null") ?? fallback; } catch { return fallback; }
  },
  set(key: string, value: unknown) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage unavailable */ } }
};
export const FAVORITES = "oa-saved-conversations";
export const RECENT = "oa-recent";

export function toast(text: string) {
  document.querySelector(".toast")?.remove();
  const el = h("div", { class: "toast", role: "status" }, text);
  (document.querySelector("dialog[open]") ?? document.body).append(el);
  setTimeout(() => el.remove(), 1800);
}
export const copyText = (text: string) =>
  navigator.clipboard.writeText(text).then(() => toast(t("تم النسخ", "Copied")), () => toast(t("تعذر النسخ", "Copy failed")));
export function saveFile(name: string, data: Blob | string) {
  const url = URL.createObjectURL(typeof data === "string" ? new Blob([data], { type: "text/plain;charset=utf-8" }) : data);
  h("a", { href: url, download: name.replace(/[\/\\]+/g, "_").replace(/^\.+/, "") || "file.txt" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
