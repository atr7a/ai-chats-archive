#!/usr/bin/env python3
"""Regression tests for the canonical Open Archive ETL."""
import unittest
from pathlib import Path
try:
    from . import sync
except ImportError:
    import sync

class EtlRegressionTests(unittest.TestCase):
    def test_paused_sources_are_hard_excluded(self):
        for source in (
            "sharechat-corpus/ShareChat",
            "anoynsharechat/sharechat",
            "TheChatArchive/TCA-004",
        ):
            self.assertIn(source, sync.EXCLUDED_SOURCES)
            record, reason = sync.to_record({}, source, "default", {"license": "CC-BY-NC-4.0"})
            self.assertIsNone(record)
            self.assertEqual(reason, "source_excluded_pending_license")

    def test_all_five_legacy_findings_are_blocked_by_generic_key_rule(self):
        samples = [
            "A" * 14 + "b" * 14 + "7" * 14,
            "x" * 11 + "Y" * 16 + "3" * 16,
            "Z" * 15 + "m" * 15 + "8" * 15,
            "p" * 18 + "Q" * 14 + "4" * 14,
            "R" * 13 + "s" * 17 + "6" * 17,
        ]
        for value in samples:
            with self.subTest(length=len(value)):
                self.assertTrue(sync.contains_credentials([{"role": "assistant", "content": value}]))
                self.assertEqual(sync.redact_text(value), "[REDACTED_SECRET]")

    def test_function_names_and_surrounding_code_survive_redaction(self):
        source = "def api_key_validator(value): return value\nAPI_KEY=" + "z" * 44 + "\n"
        redacted = sync.redact_text(source)
        self.assertIn("def api_key_validator(value): return value", redacted)
        self.assertIn("API_KEY=[REDACTED_SECRET]", redacted)
        self.assertTrue(redacted.endswith("\n"))

    def test_devgpt_code_blocks_use_real_newlines(self):
        parent = {"URL": "https://github.com/example/project/issues/1"}
        share = {
            "Status": 200,
            "URL": "https://chatgpt.com/share/example",
            "Conversations": [{
                "Prompt": "Build a small example",
                "Answer": "Here is the implementation",
                "ListOfCode": [{"Type": "python", "Content": "print('ok')"}],
            }],
        }
        row = sync._share_to_row(parent, share)
        self.assertIsNotNone(row)
        answer = row["messages"][1]["content"]
        self.assertIn("\n\n```python", answer)
        self.assertNotIn("\\n\\n", answer)

    def test_clean_transcript_is_not_changed(self):
        source = "The API_KEY variable is loaded from the environment."
        self.assertEqual(sync.redact_text(source), source)
        self.assertFalse(sync.contains_credentials([{"role": "assistant", "content": source}]))

    def test_runner_has_no_runtime_monkey_patching(self):
        runner = Path(__file__).with_name("run_sync.py").read_text(encoding="utf-8")
        self.assertNotIn("_original_", runner)
        self.assertNotIn("setattr(", runner)
        self.assertIn("from sync import main", runner)

if __name__ == "__main__":
    unittest.main(verbosity=2)
