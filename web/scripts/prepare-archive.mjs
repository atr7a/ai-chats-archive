import { createHash } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(here, "..");
const publicRoot = path.join(webRoot, "public");
const archiveRoot = path.join(publicRoot, "archive");
const assetsRoot = path.join(archiveRoot, "assets");
const repository = process.env.ARCHIVE_REPOSITORY || "atr7a/ai-chats-archive";
const base = process.env.VERCEL === "1" ? "/" : "/ai-chats-archive/";
const apiHeaders = { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" };

async function fetchJson(url) {
  const response = await fetch(url, { headers: apiHeaders });
  if (!response.ok) {
    const error = new Error(`GitHub API request failed: HTTP ${response.status} (${url})`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}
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

async function main() {
  let release;
  try {
    release = await fetchJson(`https://api.github.com/repos/${repository}/releases/latest`);
  } catch (error) {
    if (error.status === 404) return writeNoRelease();
    throw error;
  }

  const manifestAsset = (release.assets || []).find(asset => asset.name === "manifest.json");
  if (!manifestAsset) throw new Error("Latest GitHub Release has no manifest.json; refusing to build an incomplete archive.");
  const manifestResponse = await fetch(manifestAsset.browser_download_url);
  if (!manifestResponse.ok) throw new Error(`Could not download release manifest: HTTP ${manifestResponse.status}`);
  const manifest = await manifestResponse.json();
  if (!manifest.assets?.index || !manifest.assets?.shards || !manifest.checksums) {
    throw new Error("Release manifest is missing required assets or checksums.");
  }

  const requiredNames = new Set([
    path.basename(new URL(manifest.assets.index).pathname),
    ...Object.values(manifest.assets.shards).map(url => path.basename(new URL(url).pathname))
  ]);
  const releaseAssets = new Map((release.assets || []).map(asset => [asset.name, asset]));
  await rm(archiveRoot, { recursive: true, force: true });
  await mkdir(assetsRoot, { recursive: true });

  for (const name of requiredNames) {
    const asset = releaseAssets.get(name);
    if (!asset) throw new Error(`Release asset missing: ${name}`);
    const response = await fetch(asset.browser_download_url);
    if (!response.ok) throw new Error(`Could not download ${name}: HTTP ${response.status}`);
    const buffer = Buffer.from(await response.arrayBuffer());
    const expected = manifest.checksums[name];
    if (!expected || sha256(buffer) !== expected.toLowerCase()) {
      throw new Error(`SHA-256 verification failed for release asset ${name}`);
    }
    await writeFile(path.join(assetsRoot, name), buffer);
    console.log(`ARCHIVE_ASSET: ${name} ${buffer.length} bytes verified`);
  }

  manifest.status = "available";
  manifest.assets.index = localAsset(path.basename(new URL(manifest.assets.index).pathname));
  for (const [key, url] of Object.entries(manifest.assets.shards)) {
    manifest.assets.shards[key] = localAsset(path.basename(new URL(url).pathname));
  }
  if (manifest.checksums_file) manifest.checksums_file = "";
  await writeFile(path.join(archiveRoot, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log(`ARCHIVE_RELEASE: ${release.tag_name}; conversations=${manifest.conversation_count ?? "unknown"}; shards=${requiredNames.size - 1}`);
}

await main();
