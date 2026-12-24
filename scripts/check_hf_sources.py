import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://datasets-server.huggingface.co"
TOKEN = os.environ.get("HF_TOKEN", "").strip()

SOURCES = [
    ("allenai/WildChat-4.8M", {"default"}, False),
    ("TheChatArchive/TCA-004", {"default"}, False),
    ("anoynsharechat/sharechat", {"claude", "gemini", "perplexity"}, False),
    ("sharechat-corpus/ShareChat", {
        "chatgpt", "deepseek", "grok_in_x", "kimi", "qwen",
        "copilot", "manus", "devv", "vercel_v0", "doubao", "zai"
    }, True),
]


def get_json(path, params, token=None):
    url = API + path + "?" + urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": "ai-chats-archive-source-smoke/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=60) as response:
            status = response.status
            body = response.read()
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {error.code} for {url}: {body}") from error
    except URLError as error:
        raise RuntimeError(f"Network error for {url}: {error}") from error
    if status != 200:
        raise RuntimeError(f"HTTP {status} for {url}")
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Non-JSON response from {url}") from error


def validate_source(dataset, required_configs, gated):
    token = TOKEN if gated else None
    if gated and not token:
        print(f"SKIP gated dataset={dataset}: HF_TOKEN secret is unavailable")
        return

    split_data = get_json("/splits", {"dataset": dataset}, token)
    split_rows = split_data.get("splits") or []
    available = {}
    for item in split_rows:
        available.setdefault(item.get("config"), set()).add(item.get("split"))

    missing = sorted(config for config in required_configs if "train" not in available.get(config, set()))
    if missing:
        raise RuntimeError(f"{dataset}: missing train configs: {', '.join(missing)}")
    print(f"SPLITS_OK dataset={dataset} configs={len(required_configs)}")

    for config in sorted(required_configs):
        payload = get_json("/rows", {
            "dataset": dataset,
            "config": config,
            "split": "train",
            "offset": 0,
            "length": 2,
        }, token)
        rows = payload.get("rows") or []
        if not rows:
            raise RuntimeError(f"{dataset}/{config}: HTTP 200 but rows is empty")
        row = rows[0].get("row") or {}
        if not isinstance(row, dict):
            raise RuntimeError(f"{dataset}/{config}: malformed row payload")
        if dataset == "anoynsharechat/sharechat":
            has_messages = any(isinstance(row.get(key), list) for key in ("conversation", "messages", "turns", "chat"))
            has_text = bool(row.get("plain_text") or row.get("text"))
            if not (has_messages or has_text):
                raise RuntimeError(f"{dataset}/{config}: row has no recognized conversation content fields: {sorted(row)}")
        print(f"ROWS_OK dataset={dataset} config={config} rows={len(rows)} fields={len(row)}")


def main():
    failures = []
    for dataset, configs, gated in SOURCES:
        try:
            validate_source(dataset, configs, gated)
        except Exception as error:
            failures.append((dataset, str(error)))
            print(f"FAILED dataset={dataset}: {error}", flush=True)
    if failures:
        for dataset, error in failures:
            print(f"ERROR {dataset}: {error}", file=sys.stderr)
        raise SystemExit(1)
    print("SUCCESS: all configured live Hugging Face sources returned train splits and sample rows")


if __name__ == "__main__":
    main()
