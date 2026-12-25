#!/usr/bin/env python3
"""Backward-compatible test entry point for canonical ETL secret filtering."""
try:
    from . import sync
except ImportError:
    import sync

def main():
    token = "A" * 14 + "b" * 14 + "7" * 14
    cases = [
        ("API_KEY=" + token, "API_KEY=[REDACTED_SECRET]"),
        ("Bearer " + token, "Bearer [REDACTED_SECRET]"),
        ("def api_key_validator(value): return value", "def api_key_validator(value): return value"),
        ("ordinary explanation about API_KEY", "ordinary explanation about API_KEY"),
    ]
    for source, expected in cases:
        actual = sync.redact_text(source)
        assert actual == expected, (actual, expected)
    assert sync.contains_credentials([{"role":"assistant","content":token}])
    print("Canonical ETL secret redaction regression checks passed.")

if __name__ == "__main__":
    main()
