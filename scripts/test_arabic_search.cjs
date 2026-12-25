const assert = require("node:assert/strict");
function normalizeArabic(value) {
  return String(value || "").normalize("NFKC")
    .replace(/[\u064B-\u065F\u0670\u0640]/gu, "")
    .replace(/[أإآ]/gu, "ا").replace(/ى/gu, "ي").replace(/ة/gu, "ه")
    .toLowerCase();
}
function tokens(value) {
  return [...new Set(normalizeArabic(value).match(/[\p{L}\p{N}+#.-]{2,}/gu) || [])];
}
assert.deepEqual(tokens("إِنشاءُ مُوقِعٍ برمجي"), ["انشاء", "موقع", "برمجي"]);
assert.deepEqual(tokens("الفتاة في المستشفى"), ["الفتاه", "في", "المستشفي"]);
assert.deepEqual(tokens("Build React app 2026"), ["build", "react", "app", "2026"]);
assert.deepEqual(tokens("أ إ آ ى ة"), []);
console.log("Arabic/English Unicode token normalization tests passed.");
