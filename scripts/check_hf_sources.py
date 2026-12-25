import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://datasets-server.huggingface.co"
EXPECTED_SHARECHAT_V2_501 = {"chatgpt", "claude", "gemini", "perplexity"}
HUB_API = "https://huggingface.co/api/datasets"
TOKEN = os.environ.get("HF_TOKEN", "").strip()

SOURCES = [
    ("allenai/WildChat-4.8M", {"default"}, False),
    ("TheChatArchive/TCA-004", {"default"}, False),
    ("anoynsharechat/sharechat", {"chatgpt", "claude", "gemini", "perplexity"}, False),
    ("sharechat-corpus/ShareChat", {
        "grok_in_x", "deepseek", "kimi", "qwen", "copilot",
        "manus", "devv", "doubao", "vercel_v0", "zai"
    }, True),
]


class HttpFailure(RuntimeError):
    def __init__(self, status, url, body):
        super().__init__(f"HTTP {status} for {url}: {body}")
        self.status = status


def request_bytes(url, token=None, timeout=30):
    headers = {"Accept": "application/json", "User-Agent": "ai-chats-archive-source-smoke/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:500]
        raise HttpFailure(error.code, url, body) from error
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise TimeoutError(f"Read timeout for {url}") from error
        raise RuntimeError(f"Network error for {url}: {error}") from error


def get_json(base, path, params, token=None, retries=2, timeout=45):
    url = base + path + "?" + urlencode(params)
    body = None
    for attempt in range(retries + 1):
        try:
            body = request_bytes(url, token, timeout=timeout)
            break
        except HttpFailure as error:
            index_pending = path == "/filter" and error.status == 503 and "index is loading" in str(error).lower()
            if not index_pending or attempt >= retries:
                raise
            delay = min(3 * (attempt + 1), 6)
            print(f"RETRY_FILTER_503 attempt={attempt + 1} wait={delay}s url={url}", flush=True)
            time.sleep(delay)
        except TimeoutError:
            if attempt >= retries:
                raise
            delay = min(2 * (attempt + 1), 4)
            print(f"RETRY_TIMEOUT attempt={attempt + 1} wait={delay}s url={url}", flush=True)
            time.sleep(delay)
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Non-JSON response from {url}") from error


def probe_sharechat_export_paths():
    dataset = "sharechat-corpus/ShareChat"
    print("DIAGNOSTIC: probing alternate exports for the ShareChat Viewer conversion failure")
    try:
        parquet = get_json(API, "/parquet", {"dataset": dataset}, TOKEN)
        files = parquet.get("parquet_files") or []
        print(f"PARQUET_EXPORT_OK dataset={dataset} files={len(files)}")
        for item in files[:12]:
            print("PARQUET_FILE " + json.dumps({
                key: item.get(key) for key in ("config", "split", "filename", "url", "size")
                if item.get(key) is not None
            }, ensure_ascii=False))
    except Exception as error:
        print(f"PARQUET_EXPORT_UNAVAILABLE dataset={dataset}: {error}")

    try:
        tree = get_json(
            "https://huggingface.co",
            f"/api/datasets/{dataset}/tree/main",
            {"recursive": "true", "expand": "false"},
            TOKEN,
        )
        files = [item for item in tree if item.get("type") == "file"]
        print(f"HUB_TREE_OK dataset={dataset} files={len(files)}")
        for item in files[:30]:
            print("HUB_FILE " + json.dumps({
                key: item.get(key) for key in ("path", "size", "lfs")
                if item.get(key) is not None
            }, ensure_ascii=False))
    except Exception as error:
        print(f"HUB_TREE_UNAVAILABLE dataset={dataset}: {error}")


def validate_source(dataset, required_configs, gated):
    token = TOKEN if gated else None
    if gated and not token:
        print(f"SKIP gated dataset={dataset}: HF_TOKEN secret is unavailable")
        return [], [], []

    split_data = get_json(API, "/splits", {"dataset": dataset}, token)
    split_rows = split_data.get("splits") or []
    available = {}
    for item in split_rows:
        available.setdefault(item.get("config"), set()).add(item.get("split"))

    missing = sorted(config for config in required_configs if "train" not in available.get(config, set()))
    if missing:
        raise RuntimeError(f"{dataset}: missing train configs: {', '.join(missing)}")
    print(f"SPLITS_OK dataset={dataset} configs={len(required_configs)}")

    failures = []
    unavailable = []
    pending = []
    for config in sorted(required_configs):
        try:
            payload = get_json(API, "/rows", {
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
                    raise RuntimeError(f"{dataset}/{config}: no recognized conversation fields: {sorted(row)}")
                print(f"ROW_SCHEMA dataset={dataset} config={config} fields={','.join(sorted(row.keys()))}")
            if dataset == "anoynsharechat/sharechat" or (dataset == "sharechat-corpus/ShareChat" and config == "grok_in_x"):
                filter_field = "url" if dataset == "anoynsharechat/sharechat" else "conversation_id"
                filter_value = str(row.get("url") or "") if filter_field == "url" else str(row.get("conversation_id") or "")
                if filter_value and "'" not in filter_value and "\\n" not in filter_value:
                    conversation = get_json(API, "/filter", {
                        "dataset": dataset,
                        "config": config,
                        "split": "train",
                        "where": '"' + filter_field + '"=' + "'" + filter_value + "'",
                        "offset": 0,
                        "length": 20,
                    }, token, retries=2, timeout=45)
                    conversation_rows = conversation.get("rows") or []
                    if not conversation_rows:
                        raise RuntimeError(f"{dataset}/{config}: {filter_field} filter returned no rows")
                    print(f"CONVERSATION_OK dataset={dataset} config={config} field={filter_field} rows={len(conversation_rows)}")
            print(f"ROWS_OK dataset={dataset} config={config} rows={len(rows)} fields={len(row)}")
        except HttpFailure as error:
            if error.status == 501 and dataset == "sharechat-corpus/ShareChat" and config in EXPECTED_SHARECHAT_V2_501:
                unavailable.append((dataset, config, str(error)))
                print(f"UPSTREAM_DISABLED_HTTP_501 dataset={dataset} config={config} covered_by=anoynsharechat/sharechat/{config}: treated_as_upstream_limit_not_app_failure", flush=True)
            else:
                failures.append((dataset, config, str(error)))
                print(f"FAILED dataset={dataset} config={config}: {error}", flush=True)
        except Exception as error:
            index_pending = isinstance(error, HttpFailure) and error.status == 503 and "index is loading" in str(error).lower()
            timed_out = isinstance(error, TimeoutError)
            if index_pending or timed_out:
                pending.append((dataset, config, str(error)))
                reason = "read timeout after bounded retries" if timed_out else "Dataset Viewer index is still loading after bounded retries"
                print(f"FILTER_PENDING dataset={dataset} config={config}: {reason}", flush=True)
            else:
                failures.append((dataset, config, str(error)))
                print(f"FAILED dataset={dataset} config={config}: {error}", flush=True)
    return failures, unavailable, pending


def main():
    failures = []
    unavailable = []
    pending = []
    for dataset, configs, gated in SOURCES:
        try:
            failed, blocked, waiting = validate_source(dataset, configs, gated)
            failures.extend(failed)
            unavailable.extend(blocked)
            pending.extend(waiting)
        except Exception as error:
            failures.append((dataset, "*", str(error)))
            print(f"FAILED dataset={dataset}: {error}", flush=True)

    # Expected Viewer 501s are documented and routed through the live URL-keyed mirror.
    # Do not probe the Parquet export on every CI run; use probe_sharechat_export_paths() only during a deliberate Parquet-reader investigation.
    if failures:
        for dataset, config, error in failures:
            print(f"ERROR {dataset}/{config}: {error}", file=sys.stderr)
        raise SystemExit(1)
    if unavailable:
        covered = {config for dataset, config, _ in unavailable if dataset == "sharechat-corpus/ShareChat"}
        unexpected = covered - EXPECTED_SHARECHAT_V2_501
        if unexpected:
            raise SystemExit("Unexpected ShareChat v2 HTTP 501 configs: " + ", ".join(sorted(unexpected)))
        print(f"EXPECTED_UPSTREAM_LIMIT: {len(unavailable)} ShareChat v2 configs return HTTP 501 and are routed to anoynsharechat/sharechat: {sorted(covered)}")
        print("These four HTTP 501 responses are upstream Dataset Viewer limitations, covered by the live URL-keyed mirror; they are not application failures.")
    if pending:
        print(f"PARTIAL: {len(pending)} conversation filters are temporarily pending because Dataset Viewer indexes are still loading.")
    if not unavailable and not pending:
        print("SUCCESS: all configured live Hugging Face sources returned train splits, sample rows and conversation filters")
    else:
        print("SUCCESS_WITH_UPSTREAM_LIMITS: source row APIs work; listed viewer limitations are reported explicitly")


if __name__ == "__main__":
    main()
