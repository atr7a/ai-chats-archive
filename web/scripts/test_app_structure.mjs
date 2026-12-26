import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve("web/src");
const read = p => fs.readFileSync(path.join(root, p), "utf8");
const reader = read("lib/reader.ts"), archive = read("lib/archive.ts"), app = read("lib/app.ts"), css = read("styles/tokens.css");
for (const locale of ["ar", "en"]) for (const route of ["index", "projects", "search", "collection", "read"])
  assert.ok(fs.existsSync(path.join(root, "pages", locale, route + ".astro")), `missing ${locale}/${route}`);
assert.ok(reader.includes('setAttribute("sandbox", "allow-scripts")') && !reader.includes("allow-same-origin"));
assert.ok(reader.includes("Content-Security-Policy") && reader.includes("connect-src"));
assert.ok(reader.includes("DOMPurify.sanitize"));
assert.ok(archive.includes("DecompressionStream") && archive.includes("verifyReleaseAsset"));
assert.ok(app.includes("normalize("));
assert.equal(/(?:margin|padding)-(?:left|right)\s*:/.test(css), false, "use logical CSS properties only");
console.log("App structure, locales and reader safety checks passed.");
