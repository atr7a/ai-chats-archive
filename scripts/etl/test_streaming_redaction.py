#!/usr/bin/env python3
"""Regression checks for value-only credential redaction."""
from run_sync import redact_text, VALUE_PATTERNS, etl

def check(source: str, expected: str) -> None:
    actual = redact_text(source)
    assert actual == expected, f"Unexpected redaction: {actual!r}"

discord = "A" * 24 + "." + "B" * 6 + "." + "C" * 27
check("Discord bot token: " + discord + " keep this explanation.", "Discord bot token: [REDACTED_SECRET] keep this explanation.")
check("bot_token = '" + discord + "'; print('keep me')", "bot_token = '[REDACTED_SECRET]'; print('keep me')")
check("Authorization: Bearer " + "x" * 32 + " stays documented", "Authorization: Bearer [REDACTED_SECRET] stays documented")
check("API_KEY=" + "z" * 28 + " and the code continues", "API_KEY=[REDACTED_SECRET] and the code continues")
check("Contentful token: CFPAT-" + "c" * 48 + " keep this code.", "Contentful token: [REDACTED_SECRET] keep this code.")
check("def api_key_validator(value): return value", "def api_key_validator(value): return value")
check("The variable OPENAI_API_KEY is read from the environment.", "The variable OPENAI_API_KEY is read from the environment.")
assert any(pattern.search(discord) for pattern in VALUE_PATTERNS)
message = etl.message_from({"role":"assistant","content":"Keep the helper. bot_token = '" + discord + "'; return 42"})
assert message["content"] == "Keep the helper. bot_token = '[REDACTED_SECRET]'; return 42"
assert "[REDACTED_SECRET]" not in etl.REDACTION_RE.pattern
print("Value-only secret redaction checks passed.")
