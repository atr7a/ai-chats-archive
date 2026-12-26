export type Role = "user" | "assistant" | "tool" | "system";
export interface ArchiveMessage { role: Role | string; content: string; }
export interface ArchiveConversation {
  id: string; slug: string; model: string; title: string; summary: string; shard?: string;
  source: string; source_url?: string; language?: string; tags: string[];
  source_record_id?: string; license?: string; license_url?: string; attribution?: string; code_block_count?: number;
  updated_at?: string; message_count: number; quality_score: number; has_artifacts?: boolean;
  messages: ArchiveMessage[]; artifacts?: { filename: string; language: string; content: string }[];
}
export interface ArchiveManifest {
  schema_version: string; status?: "available" | "no-release"; generated_at: string;
  assets: { index: string; shards: Record<string, string> };
  checksums_file?: string; checksums: Record<string, string>; conversation_count?: number; shard_count?: number;
}
const base = import.meta.env.BASE_URL;
export async function loadManifest(): Promise<ArchiveManifest> {
  const response = await fetch(base + "archive/manifest.json", { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Local archive manifest unavailable (HTTP ${response.status}).`);
  return response.json() as Promise<ArchiveManifest>;
}
async function verifyReleaseAsset(url: string, blob: Blob, manifest: ArchiveManifest): Promise<void> {
  const assetName = decodeURIComponent(new URL(url, window.location.origin).pathname.split("/").pop() || "");
  const expected = manifest.checksums?.[assetName];
  if (!expected) throw new Error("Release manifest has no checksum for " + assetName);
  const digest = await crypto.subtle.digest("SHA-256", await blob.arrayBuffer());
  const actual = [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2,"0")).join("");
  if (actual !== expected.toLowerCase()) throw new Error("SHA-256 verification failed for " + assetName);
}
export async function loadIndex(url: string, manifest: ArchiveManifest): Promise<ArchiveConversation[]> {
  if (manifest.status === "no-release") return [];
  const response = await fetch(url);
  if (!response.ok) throw new Error("Archive index unavailable (HTTP " + response.status + ").");
  const blob = await response.blob();
  await verifyReleaseAsset(url, blob, manifest);
  const payload = JSON.parse(await blob.text());
  return Array.isArray(payload) ? payload : payload.documents ?? [];
}
export { base };
export async function loadConversation(manifest: ArchiveManifest, entry: ArchiveConversation): Promise<ArchiveConversation> {
  if (manifest.status === "no-release") throw new Error("No archive release has been published yet.");
  const asset = manifest.assets.shards[entry.shard || ""];
  if (!asset) throw new Error("Conversation shard is missing from the release manifest.");
  const response = await fetch(asset);
  if (!response.ok) throw new Error(`Conversation shard unavailable (HTTP ${response.status}).`);
  let payload: Blob = await response.blob();
  // Some hosts decompress .gz in transit; only the stored bytes can be checksummed.
  const magic = new Uint8Array(await payload.slice(0, 2).arrayBuffer());
  const compressed = magic[0] === 0x1f && magic[1] === 0x8b;
  if (compressed) {
    await verifyReleaseAsset(asset, payload, manifest);
    if (!("DecompressionStream" in globalThis)) throw new Error("This browser cannot decompress the archive shard.");
    const stream = payload.stream().pipeThrough(new DecompressionStream("gzip"));
    payload = await new Response(stream).blob();
  }
  const rows = JSON.parse(await payload.text()) as ArchiveConversation[];
  const found = rows.find(row => row.id === entry.id);
  if (!found) throw new Error("Conversation is not present in the referenced shard.");
  return found;
}
