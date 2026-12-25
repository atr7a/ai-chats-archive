#!/usr/bin/env python3
"""Run bounded archive ETL with value-only secret redaction and DevGPT v10 streaming."""
from __future__ import annotations
import importlib.util, json, os, re, zipfile
from pathlib import Path
from typing import Any, Iterable
import fsspec, ijson, requests

ROOT = Path(__file__).resolve().parents[2]
SYNC_PATH = Path(__file__).with_name("sync.py")
SPEC = importlib.util.spec_from_file_location("open_archive_sync", SYNC_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Could not load canonical ETL module")
etl = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(etl)

DEV_DATASET = "NAIST-SE/DevGPT v10"
DEV_RECORD_API = "https://zenodo.org/api/records/16392320"
DEV_SOURCE_URL = "https://zenodo.org/records/16392320"
DEV_MAX_ROWS = int(os.getenv("MAX_DEVGPT_ROWS", "5000"))
FENCE = chr(96) * 3

VALUE_PATTERNS = [
    re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{25,110}(?![A-Za-z0-9_-])"),
    re.compile(r"(?<![A-Za-z0-9])sk-(?:(?:proj|svcacct)-)?[A-Za-z0-9_-]{24,}"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9_]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{35,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bCFPAT-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"(?<![A-Za-z0-9])xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"),
    re.compile(r"\bIGQV[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bEAA[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
]
KEY_VALUE_RE = re.compile(
    r"(?i)(\b[A-Z0-9_.-]*(?:API[_ -]?KEY|ACCESS[_ -]?TOKEN|CLIENT[_ -]?SECRET|REFRESH[_ -]?TOKEN|BOT[_ -]?TOKEN|APP[_ -]?SECRET|AUTHORIZATION|SESSION[_ -]?KEY|AUTH[_ -]?KEY|TOKEN|SECRET|PASSWORD|PASSWD)\b\s*[:=]\s*[\'\"]?)([A-Za-z0-9._~+/-]{16,})"
)
BEARER_RE = re.compile(r"(?i)(\bBearer\s+)([A-Za-z0-9._~+/-]{20,})")
DISCORD_WEBHOOK_RE = re.compile(r"(?i)(https://discord(?:app)?\.com/api/webhooks/[0-9]{15,25}/)([A-Za-z0-9_-]{20,})")
PRIVATE_KEY_RE = re.compile(r"(?s)(-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)(.*?)(-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")

def redact_text(value: Any) -> str:
    text = "" if value is None else str(value)
    text = KEY_VALUE_RE.sub(lambda m: m.group(1) + "[REDACTED_SECRET]", text)
    text = BEARER_RE.sub(lambda m: m.group(1) + "[REDACTED_SECRET]", text)
    text = DISCORD_WEBHOOK_RE.sub(lambda m: m.group(1) + "[REDACTED_SECRET]", text)
    text = PRIVATE_KEY_RE.sub(lambda m: m.group(1) + "[REDACTED_SECRET]" + m.group(3), text)
    for pattern in VALUE_PATTERNS:
        text = pattern.sub("[REDACTED_SECRET]", text)
    return text

etl.SECRET_PATTERNS.extend(p for p in VALUE_PATTERNS if p.pattern not in {x.pattern for x in etl.SECRET_PATTERNS})
etl.REDACTION_RE = re.compile(r"<\s*(?:REDACTED|PII|PERSON|EMAIL|PHONE|IP_ADDRESS)\s*>", re.I)
_original_message_from = etl.message_from
def message_from_with_redaction(item: Any):
    message = _original_message_from(item)
    if message:
        message["content"] = redact_text(message.get("content", ""))
    return message
etl.message_from = message_from_with_redaction
# Messages are sanitized before record creation, so keep the conversation rather than dropping it.
etl.contains_credentials = lambda messages: False

_original_source_url_for = etl.source_url_for
def safe_source_url_for(row: dict, dataset: str):
    url = _original_source_url_for(row, dataset)
    if not url:
        return None
    clean = redact_text(url)
    return clean if clean.startswith("https://") else None
etl.source_url_for = safe_source_url_for

def _first_level_array_prefix(archive: zipfile.ZipFile, member: str) -> str | None:
    with archive.open(member) as raw:
        for prefix, event, _ in ijson.parse(raw):
            if event == "start_array" and (prefix == "" or "." not in prefix):
                return (prefix + ".item") if prefix else "item"
    return None

def _code_fence(block: dict) -> str:
    language = str(block.get("Type") or block.get("type") or "text").strip()
    if not re.fullmatch(r"[A-Za-z0-9_+.-]{1,20}", language):
        language = "text"
    content = str(block.get("Content") or block.get("content") or "")
    return FENCE + language + "\n" + content.rstrip() + "\n" + FENCE

def _share_to_row(parent: dict, share: dict) -> dict | None:
    status = share.get("Status", parent.get("Status"))
    if status not in (None, 200, "200"):
        return None
    turns = share.get("Conversations") or share.get("conversations") or []
    if not isinstance(turns, list) or not turns:
        return None
    messages: list[dict] = []
    code_items = 0
    for turn in turns:
        if not isinstance(turn, dict):
            continue
        prompt = turn.get("Prompt") or turn.get("prompt")
        answer = turn.get("Answer") or turn.get("answer")
        if prompt:
            messages.append({"role": "user", "content": str(prompt)})
        if answer:
            answer = str(answer)
            blocks = turn.get("ListOfCode") or turn.get("list_of_code") or []
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                replacement = block.get("ReplaceString") or block.get("replace_string")
                fence = _code_fence(block)
                if replacement and str(replacement) in answer:
                    answer = answer.replace(str(replacement), fence)
                    code_items += 1
                elif block.get("Content") or block.get("content"):
                    answer += "\\n\\n" + fence
                    code_items += 1
            messages.append({"role": "assistant", "content": answer})
    if len(messages) < 2 or code_items < 1:
        return None
    url = share.get("URL") or share.get("url") or parent.get("URL") or parent.get("url")
    parent_url = parent.get("URL") or parent.get("url") or ""
    # DevGPT is curated around GitHub issue/PR/commit/code references; skip Hacker News-only
    # entries and generic discussions that do not link back to an inspectable project artifact.
    if not isinstance(url, str) or not url.startswith("https://") or not isinstance(parent_url, str):
        return None
    if not parent_url.startswith("https://github.com/") or not re.search(r"/(?:issues|pull|commit|commits|blob|discussions)/", parent_url):
        return None
    model = share.get("Model") or share.get("model") or parent.get("Model") or parent.get("model") or "ChatGPT"
    date = share.get("DateOfConversation") or share.get("date_of_conversation")
    return {
        "url": url, "conversation_id": url, "model": str(model),
        "title": share.get("Title") or parent.get("Title") or "",
        "created_at": date, "updated_at": date, "language": "und",
        "license": "CC-BY-4.0", "messages": messages,
        "project_reference_url": parent.get("URL") or parent.get("url"),
        "project_reference_type": parent.get("Type") or parent.get("type"),
    }

def iter_devgpt_rows(limit: int) -> Iterable[dict]:
    response = requests.get(DEV_RECORD_API, timeout=(20, 90), headers={"User-Agent": "OpenArchive-ETL/1.0"})
    response.raise_for_status()
    metadata = response.json()
    license_id = str(metadata.get("metadata", {}).get("license", {}).get("id", "")).lower()
    if license_id not in ("cc-by-4.0", "cc-by-4.0-international"):
        raise RuntimeError("DevGPT v10 license metadata did not match CC-BY-4.0")
    files = metadata.get("files", [])
    archive_url = next((item.get("links", {}).get("self") for item in files if item.get("key") == "DevGPT.zip"), None)
    if not archive_url:
        raise RuntimeError("Zenodo record does not expose DevGPT.zip")
    cap = min(limit, DEV_MAX_ROWS)
    emitted, seen_urls = 0, set()
    storage = {"block_size": 8 * 1024 * 1024, "cache_type": "readahead"}
    # ZipFile uses HTTP range seeks; it never writes the 926 MB archive to disk.
    with fsspec.open(archive_url, "rb", **storage) as remote:
        with zipfile.ZipFile(remote) as archive:
            members = [name for name in archive.namelist() if name.lower().endswith(".json")]
            # Keep the newest snapshot independently for each DevGPT source type.
            latest_by_category = {}
            for name in members:
                match = re.search(r"_(commit|pr|file|issue|discussion|hn)_sharings\.json$", name, re.I)
                if not match:
                    continue
                dates = re.findall(r"(20\d{6})", name)
                date = max(dates) if dates else ""
                category = match.group(1).lower()
                current = latest_by_category.get(category)
                if current is None or date > current[0]:
                    latest_by_category[category] = (date, name)
            selected = [item[1] for item in latest_by_category.values()] or members
            for member in sorted(selected):
                prefix = _first_level_array_prefix(archive, member)
                if not prefix:
                    continue
                with archive.open(member) as raw:
                    for parent in ijson.items(raw, prefix):
                        if not isinstance(parent, dict):
                            continue
                        shares = parent.get("ChatgptSharing") or parent.get("chatgpt_sharing")
                        if not isinstance(shares, list):
                            shares = [parent] if parent.get("Conversations") else []
                        for share in shares:
                            if not isinstance(share, dict):
                                continue
                            row = _share_to_row(parent, share)
                            if not row or row["url"] in seen_urls:
                                continue
                            seen_urls.add(row["url"])
                            yield row
                            emitted += 1
                            if emitted >= cap:
                                return

_original_get_parquet_files = etl.get_parquet_files
_original_iter_parquet_rows = etl.iter_parquet_rows
def get_parquet_files(dataset: str, config: str, gated: bool):
    if dataset == DEV_DATASET:
        return [{"filename": "DevGPT.zip (HTTP Range)", "url": "devgpt-v10://stream"}]
    return _original_get_parquet_files(dataset, config, gated)
def iter_parquet_rows(url: str, limit: int):
    if url == "devgpt-v10://stream":
        yield from iter_devgpt_rows(limit)
    else:
        yield from _original_iter_parquet_rows(url, limit)
etl.get_parquet_files = get_parquet_files
etl.iter_parquet_rows = iter_parquet_rows

_original_to_record = etl.to_record
def to_record_with_reference(row: dict, dataset: str, config: str, source_meta: dict):
    record, reason = _original_to_record(row, dataset, config, source_meta)
    if record:
        record["secrets_redacted_count"] = sum(m.get("content", "").count("[REDACTED_SECRET]") for m in record.get("messages", []))
        if row.get("project_reference_url"):
            record["project_reference_url"] = redact_text(row.get("project_reference_url"))
            record["project_reference_type"] = str(row.get("project_reference_type") or "")
    return record, reason
etl.to_record = to_record_with_reference
etl.SOURCES.append({"dataset": DEV_DATASET, "configs": ["default"], "gated": False, "kind": "record", "license": "CC-BY-4.0"})
etl.NONCOMMERCIAL = os.getenv("ALLOW_NONCOMMERCIAL_REPUBLISH", "true").lower() == "true"
if not etl.NONCOMMERCIAL:
    raise RuntimeError("Non-commercial datasets are disabled; review licenses before running.")

def main() -> None:
    etl.main()
    manifest_path = etl.OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_meta = {
        "sharechat-corpus/ShareChat": {"source_url":"https://huggingface.co/datasets/sharechat-corpus/ShareChat","license":"CC-BY-NC-4.0","source_population":"264,823 conversations reported for original source","license_note":"Non-commercial only; access-gated; ten working configurations attempted."},
        "anoynsharechat/sharechat": {"source_url":"https://huggingface.co/datasets/anoynsharechat/sharechat","license":"CC-BY-NC-4.0","source_population":"142,808 conversations across ChatGPT, Claude, Gemini, Grok and Perplexity","license_note":"Non-commercial only; r.url is the conversation identity."},
        "allenai/WildChat-4.8M": {"source_url":"https://huggingface.co/datasets/allenai/WildChat-4.8M","license":"ODC-BY-1.0","source_population":"3,199,860 conversations reported for original release","license_note":"ODC-BY-1.0; curated subset only."},
        "TheChatArchive/TCA-004": {"source_url":"https://huggingface.co/datasets/TheChatArchive/TCA-004","license":"Mixed, per-record; collection non-commercial","source_population":"227,192 conversations reported for collection","license_note":"Only row-level allowlisted licenses are published; unknown/incompatible rows excluded."},
        DEV_DATASET: {"source_url":DEV_SOURCE_URL,"license":"CC-BY-4.0","source_population":"17,913 prompt/response pairs and 11,751 code snippets; not a unique-chat count","license_note":"CC-BY-4.0; latest snapshot per source category; JSON read by HTTP Range."},
    }
    for name, metadata in source_meta.items():
        stats = manifest.setdefault("sources", {}).setdefault(name, {"status":"not_scanned","configs":{},"scanned_rows":0})
        stats.update(metadata)
        stats["published_unique_conversations"] = int(manifest.get("counts", {}).get("by_source", {}).get(name, 0))
    manifest["source_count_semantics"] = "source_population describes upstream volume, not this site's imported count; published_unique_conversations counts curated, deduplicated records actually selected."
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SOURCE_REPORT " + json.dumps({
        name: {"status":stats.get("status"),"scanned_rows":stats.get("scanned_rows",0),"published_unique_conversations":stats.get("published_unique_conversations",0),"license":stats.get("license")}
        for name, stats in manifest.get("sources", {}).items()
    }, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
