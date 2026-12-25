#!/usr/bin/env python3
"""End-to-end tests for GitHub Release data packaging."""
import gzip
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("package_release_data.py")
SPEC = importlib.util.spec_from_file_location("package_release_data", SCRIPT)
PACKAGER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGER)

class ReleasePackagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.archive = root / "archive"
        self.chunks = self.archive / "chunks" / "chatgpt" / "programming"
        self.chunks.mkdir(parents=True)
        self.out = root / "release-data"
        (self.chunks / "part-0001.json").write_text('[{"id":"conv-1"}]', encoding="utf-8")
        (self.archive / "search-index.json").write_text(json.dumps({"documents":[{"id":"conv-1","shard":"chunks/chatgpt/programming/part-0001.json"}]}), encoding="utf-8")
        self.source_manifest = {"sync_status":"complete","counts":{"by_source":{"allenai/WildChat-4.8M":1}}}
        (self.archive / "manifest.json").write_text(json.dumps(self.source_manifest), encoding="utf-8")
        self.patchers = [
            patch.object(PACKAGER, "ARCHIVE", self.archive),
            patch.object(PACKAGER, "OUT", self.out),
            patch.object(PACKAGER, "TAG", "archive-data-test"),
            patch.object(PACKAGER, "REPOSITORY", "atr7a/ai-chats-archive"),
        ]
        for item in self.patchers: item.start()

    def tearDown(self):
        for item in reversed(self.patchers): item.stop()
        self.tmp.cleanup()

    def test_builds_compressed_shard_manifest_and_checksums(self):
        PACKAGER.main()
        assets = list(self.out.iterdir())
        self.assertEqual({p.name for p in assets}, {"manifest.json","SHA256SUMS","search-index.json","chunk-chatgpt-programming-part-0001.json.gz"})
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("search-index.json", manifest["checksums"])
        self.assertEqual(manifest["shard_count"], 1)
        shard = self.out / "chunk-chatgpt-programming-part-0001.json.gz"
        self.assertEqual(gzip.decompress(shard.read_bytes()), b'[{"id":"conv-1"}]')
        self.assertIn(manifest["checksums"]["search-index.json"], (self.out / "SHA256SUMS").read_text(encoding="utf-8"))

    def test_refuses_partial_snapshot(self):
        self.source_manifest["sync_status"] = "partial"
        (self.archive / "manifest.json").write_text(json.dumps(self.source_manifest), encoding="utf-8")
        with self.assertRaises(SystemExit): PACKAGER.main()
        self.assertFalse(self.out.exists())

    def test_refuses_paused_sources(self):
        self.source_manifest["counts"]["by_source"] = {"TheChatArchive/TCA-004":1}
        (self.archive / "manifest.json").write_text(json.dumps(self.source_manifest), encoding="utf-8")
        with self.assertRaises(SystemExit): PACKAGER.main()
        self.assertFalse(self.out.exists())

if __name__ == "__main__":
    unittest.main(verbosity=2)
