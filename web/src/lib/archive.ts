export type Role = "user" | "assistant" | "tool" | "system";
export interface ArchiveMessage { role: Role | string; content: string; }
export interface ArchiveConversation {
  id: string; slug: string; model: string; title: string; summary: string;
  source: string; source_url?: string; language?: string; tags: string[];
  updated_at?: string; message_count: number; quality_score: number;
  messages: ArchiveMessage[]; artifacts?: { filename: string; language: string; content: string }[];
}
export interface ArchiveManifest {
  schema_version: string; generated_at: string; assets: { index: string; shards: string[] };
  checksums: Record<string, string>;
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
