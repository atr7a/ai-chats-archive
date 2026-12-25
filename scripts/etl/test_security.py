#!/usr/bin/env python3
"""Credential detector regression checks. These are synthetic detector strings only."""
import ast
import re
from pathlib import Path

source = Path(__file__).resolve().parent / "sync.py"
tree = ast.parse(source.read_text(encoding="utf-8"))
patterns = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SECRET_PATTERNS" for t in node.targets):
        patterns = [re.compile(ast.literal_eval(call.args[0])) for call in node.value.elts]
        break
assert patterns, "SECRET_PATTERNS must be defined in the ETL"

def detected(value: str) -> bool:
    return any(pattern.search(value) for pattern in patterns)

cases = [
    "sk-" + "x" * 32,
    "sk-proj-" + "x" * 36,
    "ghp_" + "x" * 40,
    "github_pat_" + "x" * 45,
    "AKIA" + "A" * 16,
    "AIza" + "a" * 35,
    "xoxb-" + "a-" * 10,
    "sk_live_" + "x" * 24,
    "OPENAI_API_KEY=" + "x" * 24,
    "-----BEGIN PRIVATE KEY-----",
    "IGQV" + "a" * 40,
    "EAAJ" + "B" * 40,
    "ya29." + "q" * 30,
    "GOCSPX-" + "x" * 30,
    "access_token=" + "t" * 30,
    "Authorization: Bearer " + "b" * 32,
    "eyJ" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12,
    "IG" + "Q" + "v" * 40,
    "EAAG" + "B" * 42,
    "Instagram access token: " + "aB9_" * 12
]
for sample in cases:
    assert detected(sample), "Credential-like string not detected: " + sample[:12]
for benign in [
    "Please create a Python function named api_key_validator without real credentials.",
    "This code uses process.env.OPENAI_API_KEY but does not include its value.",
    "OpenAI API keys should be kept in a secret manager."
]:
    assert not detected(benign), "False positive in ordinary explanatory text: " + benign
print("ETL secret filter checks passed: common credential formats detected; benign discussion retained.")
