const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(root, "site/index.html"), "utf8");
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length, 1, "v7 must keep exactly one inline application script");
assert.equal(html.includes("innerHTML"), false, "rendering must not use innerHTML");
assert.ok(html.includes('lang="ar"') && html.includes('dir="rtl"'), "required Arabic source markers must remain");
assert.ok(html.includes("TheChatArchive/TCA-004"), "TCA-004 source marker must remain");
assert.ok(html.includes("allenai/WildChat-4.8M"), "WildChat source marker must remain");
assert.ok(html.includes("ShareChat v2") && html.includes("sourceUrl") && html.includes("license"), "v6 source markers must remain");

const js = scripts[0][1];
for (const id of ["homeBackBtn", "readerHomeBtn", "brandHomeBtn", "brandBackBtn", "homeThemeBtn", "readerThemeBtn"]) {
  assert.ok(html.includes('id="' + id + '"'), "missing navigation/theme control: " + id);
}
assert.equal((html.match(/data-ui-lang=/g) || []).length, 4, "EN/AR switches must exist in both top bars");
for (const marker of [
  'localStorage.setItem("open_archive_language"',
  'document.documentElement.lang = uiLanguage',
  'document.documentElement.dir = uiLanguage === "ar" ? "rtl" : "ltr"',
  'function setUiLanguage(language)',
  'function toggleTheme()',
  'function backHome()',
  'filterModel = "all"; filterLang = "all"; filterCodeOnly = false; filterNoShort = true'
]) assert.ok(js.includes(marker), "missing v7 behavior: " + marker);

for (const modelId of ["vercel_v0", "devv", "zai", "doubao"]) {
  assert.ok(js.includes('id === "' + modelId + '"'), "missing custom SVG mark: " + modelId);
}
assert.ok(js.includes("#6366F1"), "Devv mark must use its indigo identity");
assert.ok(html.includes("#0B0D12") && html.includes("#13151B"), "dark home and reader surfaces must be defined");
assert.ok(html.includes("#1E222B") && html.includes("#0E1117") && html.includes("#ECEEF2"), "dark conversation and code contrast must be defined");
assert.ok(js.includes('setAttribute("dir", "auto")') && html.includes("unicode-bidi:plaintext"), "conversation text must use browser-native automatic direction");
assert.ok(js.includes('const API = "/api/hf"'), "live archive API must remain the only frontend data endpoint");

// Exercise the actual UI string-localization function in isolation.
const dictStart = js.indexOf("  const UI_TRANSLATIONS = {");
const reverseStart = js.indexOf("\n  const UI_REVERSE_TRANSLATIONS", dictStart);
const localizeStart = js.indexOf("  function localizeUiText(value)", reverseStart);
const localizeEnd = js.indexOf("\n  function isSourceContentNode", localizeStart);
assert.ok(dictStart >= 0 && reverseStart > dictStart && localizeStart > reverseStart && localizeEnd > localizeStart, "localization map and function must exist");
const dictSource = js.slice(dictStart, reverseStart);
const localizeSource = js.slice(localizeStart, localizeEnd);
const localizer = new Function(dictSource + 
  "\nconst UI_REVERSE_TRANSLATIONS = Object.fromEntries(Object.entries(UI_TRANSLATIONS).map(([ar,en]) => [en,ar]));" +
  "\nlet uiLanguage='en';" + localizeSource +
  "\nreturn { localizeUiText, setLanguage(value){uiLanguage=value;} };")();

assert.equal(localizer.localizeUiText("المفضلة"), "Favorites");
assert.equal(localizer.localizeUiText("إعدادات القراءة"), "Reader settings");
assert.equal(localizer.localizeUiText("12 رسالة · كود"), "12 messages · code");
assert.equal(localizer.localizeUiText('نتائج "python"'), 'Search results for "python"');
assert.equal(localizer.localizeUiText("تطوير ويب"), "Web development");
localizer.setLanguage("ar");
assert.equal(localizer.localizeUiText("Favorites"), "المفضلة");
assert.equal(localizer.localizeUiText("Reader settings"), "إعدادات القراءة");
assert.equal(localizer.localizeUiText("12 messages · code"), "12 رسالة · كود");
assert.equal(localizer.localizeUiText('Search results for "python"'), 'نتائج "python"');
assert.equal(localizer.localizeUiText("Web development"), "تطوير ويب");

console.log("v7 UI checks passed: bilingual strings, navigation, themes, SVG marks, live API and safe rendering.");
