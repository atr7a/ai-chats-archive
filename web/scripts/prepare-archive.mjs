import { createHash } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync, gzipSync } from "node:zlib";
import { cleanRecord, indexEntry } from "./archive-transform.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(here, "..");
const publicRoot = path.join(webRoot, "public");
const archiveRoot = path.join(publicRoot, "archive");
const assetsRoot = path.join(archiveRoot, "assets");
const repository = process.env.ARCHIVE_REPOSITORY || "atr7a/ai-chats-archive";
const base = process.env.VERCEL === "1" ? "/" : "/ai-chats-archive/";
function sha256(buffer) {
  return createHash("sha256").update(buffer).digest("hex");
}
function localAsset(name) {
  return `${base}archive/assets/${encodeURIComponent(name)}`;
}
async function writeNoRelease() {
  await rm(archiveRoot, { recursive: true, force: true });
  await mkdir(archiveRoot, { recursive: true });
  const manifest = {
    schema_version: "1.0.0",
    status: "no-release",
    generated_at: new Date().toISOString(),
    conversation_count: 0,
    shard_count: 0,
    assets: { index: "", shards: {} },
    checksums: {}
  };
  await writeFile(path.join(archiveRoot, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log("ARCHIVE_RELEASE: none published; generated an empty, valid local manifest.");
}

async function download(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const error = new Error(`Download failed: HTTP ${response.status} (${url})`);
    error.status = response.status;
    throw error;
  }
  return Buffer.from(await response.arrayBuffer());
}

async function main() {
  // Plain download URLs: the GitHub REST API is rate limited on shared build machines.
  let manifest;
  try {
    manifest = JSON.parse(await download(`https://github.com/${repository}/releases/latest/download/manifest.json`));
  } catch (error) {
    if (error.status === 404) return writeNoRelease();
    throw error;
  }
  if (!manifest.assets?.shards || !manifest.checksums) {
    throw new Error("Release manifest is missing required assets or checksums.");
  }

  await rm(archiveRoot, { recursive: true, force: true });
  await mkdir(assetsRoot, { recursive: true });

  const documents = [];
  const seen = new Set();
  const checksums = {};
  const shards = {};
  for (const [key, url] of Object.entries(manifest.assets.shards)) {
    const name = path.basename(new URL(url).pathname);
    const buffer = await download(url);
    if (sha256(buffer) !== manifest.checksums[name]?.toLowerCase()) {
      throw new Error(`SHA-256 verification failed for release asset ${name}`);
    }
    const rows = [];
    for (const record of JSON.parse(gunzipSync(buffer))) {
      const clean = cleanRecord(record);
      const fingerprint = sha256(clean.messages.map(m => m.content).join("\n"));
      if (seen.has(fingerprint)) continue;
      seen.add(fingerprint);
      rows.push(clean);
      documents.push(indexEntry(clean, key));
    }
    const output = gzipSync(JSON.stringify(rows), { level: 9 });
    await writeFile(path.join(assetsRoot, name), output);
    checksums[name] = sha256(output);
    shards[key] = localAsset(name);
  }

  documents.sort((a, b) => b.quality_score - a.quality_score);
  const index = Buffer.from(JSON.stringify({ documents }));
  await writeFile(path.join(assetsRoot, "search-index.json"), index);
  checksums["search-index.json"] = sha256(index);

  const tally = field => documents.reduce((all, d) => ({ ...all, [d[field]]: (all[d[field]] || 0) + 1 }), {});
  const published = {
    ...manifest,
    status: "available",
    assets: { index: localAsset("search-index.json"), shards },
    checksums,
    checksums_file: "",
    conversation_count: documents.length,
    shard_count: Object.keys(shards).length,
    project_count: documents.filter(d => d.has_artifacts).length,
    languages: tally("language")
  };
  await writeFile(path.join(archiveRoot, "manifest.json"), JSON.stringify(published, null, 2) + "\n");
  console.log(`ARCHIVE_RELEASE: ${manifest.release_tag}; conversations=${documents.length}; languages=${JSON.stringify(published.languages)}`);
}

await main();
