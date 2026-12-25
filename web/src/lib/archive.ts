export type Role = "user" | "assistant" | "tool" | "system";
export interface ArchiveMessage { role: Role | string; content: string; }
export interface ArchiveConversation {
  id: string; slug: string; model: string; title: string; summary: string; shard?: string;
  source: string; source_url?: string; language?: string; tags: string[];
  updated_at?: string; message_count: number; quality_score: number;
  messages: ArchiveMessage[]; artifacts?: { filename: string; language: string; content: string }[];
}
export interface ArchiveManifest {
  schema_version: string; generated_at: string; assets: { index: string; shards: Record<string, string> };
  checksums_file?: string; conversation_count?: number; shard_count?: number;
}
const base = import.meta.env.BASE_URL;
export async function loadManifest(): Promise<ArchiveManifest> {
  const url = import.meta.env.PUBLIC_ARCHIVE_MANIFEST_URL;
  if (!url) throw new Error("Archive release manifest URL is not configured.");
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Archive manifest unavailable (HTTP ${response.status}).`);
  return response.json() as Promise<ArchiveManifest>;
}
export async function loadIndex(url: string): Promise<ArchiveConversation[]> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Archive index unavailable (HTTP ${response.status}).`);
  const payload = await response.json();
  return Array.isArray(payload) ? payload : payload.documents ?? [];
}
export { base };

export async function loadConversation(manifest: ArchiveManifest, entry: ArchiveConversation): Promise<ArchiveConversation> {
  const asset = manifest.assets.shards[entry.shard || ""];
  if (!asset) throw new Error("Conversation shard is missing from the release manifest.");
  const response = await fetch(asset);
  if (!response.ok) throw new Error(`Conversation shard unavailable (HTTP ${response.status}).`);
  let payload: Blob = await response.blob();
  if (asset.endsWith(".gz")) {
    if (!("DecompressionStream" in globalThis)) throw new Error("This browser cannot decompress the archive shard.");
    const stream = payload.stream().pipeThrough(new DecompressionStream("gzip"));
    payload = await new Response(stream).blob();
  }
  const rows = JSON.parse(await payload.text()) as ArchiveConversation[];
  const found = rows.find(row => row.id === entry.id);
  if (!found) throw new Error("Conversation is not present in the referenced shard.");
  return found;
}
