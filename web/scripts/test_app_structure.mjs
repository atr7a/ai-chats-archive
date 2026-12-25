import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve("web/src");
const read = p => fs.readFileSync(path.join(root,p),"utf8");
const layout = read("layouts/BaseLayout.astro");
const reader = read("components/ChatReader.astro");
const archive = read("lib/archive.ts");
const css = read("styles/tokens.css");
for (const locale of ["ar","en"]) {
  assert.ok(fs.existsSync(path.join(root,"pages",locale,"index.astro")), "missing locale home: "+locale);
  for (const route of ["projects","search","collection","read"]) {
    assert.ok(fs.existsSync(path.join(root,"pages",locale,route+".astro")), "missing "+locale+"/"+route);
  }
}
assert.equal((layout.match(/<a href=\{path\}/g)||[]).length,1,"navigation links are rendered from one route list");
assert.equal((layout.match(/const labels =/g)||[]).length,1);
assert.ok(layout.includes("grid-template-columns:repeat(4,1fr)") || css.includes("repeat(4,1fr)"));
assert.ok(reader.includes('import { marked }'));
assert.ok(reader.includes('import { createHighlighter } from "shiki"'));
assert.ok(reader.includes('import katex from "katex"'));
assert.ok(reader.includes('import DOMPurify from "dompurify"'));
assert.ok(reader.includes('import JSZip from "jszip"'));
assert.ok(reader.includes('setAttribute("sandbox","allow-scripts")'));
assert.ok(reader.includes("Content-Security-Policy"));
assert.ok(reader.includes('body.setAttribute("dir","auto")'));
assert.ok(reader.includes('<bdi dir="ltr">') || reader.includes('dir="ltr"'));
assert.ok(archive.includes("DecompressionStream") && archive.includes("manifest.assets.shards"));
assert.ok(archive.includes("crypto.subtle.digest") && archive.includes("verifyReleaseAsset"));
assert.ok(css.includes("padding-inline") && css.includes("padding-block"));
assert.equal(/(?:margin|padding|inset)-(?:left|right)\s*:/.test(css),false,"use logical CSS properties only");
assert.ok(!reader.includes("demo transcript data") && reader.includes("No demo transcript"));
console.log("Astro app structure, locales, reader safety and logical CSS checks passed.");
