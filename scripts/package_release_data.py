#!/usr/bin/env python3
"""Package the curated archive into immutable, checksummed GitHub Release assets."""
from __future__ import annotations
import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "site" / "data" / "archive"
OUT = ROOT / "release-data"
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "atr7a/ai-chats-archive")
TAG = os.environ.get("ARCHIVE_RELEASE_TAG")

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def main() -> None:
    if not TAG:
        raise SystemExit("ARCHIVE_RELEASE_TAG is required.")
    chunks = sorted((ARCHIVE / "chunks").rglob("*.json"))
    index_path = ARCHIVE / "search-index.json"
    source_manifest_path = ARCHIVE / "manifest.json"
    if not chunks or not index_path.is_file() or not source_manifest_path.is_file():
        raise SystemExit("No generated chunks, search index or ETL manifest; run the curated ETL and site builder first.")
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("sync_status") != "complete":
        raise SystemExit("Refusing to publish a partial or incomplete ETL snapshot.")
    allowed_sources = {"allenai/WildChat-4.8M", "NAIST-SE/DevGPT v10"}
    actual_sources = set(source_manifest.get("counts", {}).get("by_source", {}))
    if not actual_sources.issubset(allowed_sources):
        raise SystemExit("Refusing to publish data from a source outside the license allowlist.")
    OUT.mkdir(parents=True, exist_ok=True)
    checksums: list[str] = []
    shards: dict[str, str] = {}
    asset_checksums: dict[str, str] = {}
    release_base = f"https://github.com/{REPOSITORY}/releases/download/{TAG}"
    for source in chunks:
        key = source.relative_to(ARCHIVE).as_posix()
        asset_name = "chunk-" + "-".join(source.relative_to(ARCHIVE / "chunks").with_suffix("").parts) + ".json.gz"
        target = OUT / asset_name
        with source.open("rb") as src, target.open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as zipped:
                while block := src.read(1024 * 1024):
                    zipped.write(block)
        digest = sha256(target)
        checksums.append(f"{digest}  {asset_name}")
        asset_checksums[asset_name] = digest
        shards[key] = f"{release_base}/{asset_name}"
    index_target = OUT / "search-index.json"
    index_target.write_bytes(index_path.read_bytes())
    index_digest = sha256(index_target)
    checksums.append(f"{index_digest}  search-index.json")
    asset_checksums["search-index.json"] = index_digest
    manifest = {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "repository": REPOSITORY,
        "release_tag": TAG,
        "assets": {
            "index": f"{release_base}/search-index.json",
            "shards": shards,
        },
        "checksums_file": f"{release_base}/SHA256SUMS",
        "checksums": asset_checksums,
        "conversation_count": len(json.loads(index_path.read_text(encoding="utf-8")).get("documents", [])),
        "shard_count": len(shards),
    }
    manifest_path = OUT / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checksums.append(f"{sha256(manifest_path)}  manifest.json")
    (OUT / "SHA256SUMS").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    print(json.dumps({"assets": len(checksums) + 1, "shards": len(shards), "index_bytes": index_target.stat().st_size, "conversation_count": manifest["conversation_count"]}, sort_keys=True))

if __name__ == "__main__":
    main()
