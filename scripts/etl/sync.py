#!/usr/bin/env python3
"""License-aware Parquet ETL. Only source records are emitted; no sample data."""
from __future__ import annotations

import hashlib
import ijson
import zipfile
import json
import os
import re
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlencode

import fsspec
import pyarrow.parquet as pq
import requests
from unidecode import unidecode

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "data" / "archive"
API = "https://datasets-server.huggingface.co"
MODELS = {
    "chatgpt": ["chatgpt", "openai", "gpt", "gpt-3.5", "gpt-4", "gpt-4o"],
    "claude": ["claude", "anthropic"], "gemini": ["gemini", "google"],
    "grok": ["grok", "xai"], "deepseek": ["deepseek"], "perplexity": ["perplexity"],
    "kimi": ["kimi", "moonshot"], "qwen": ["qwen", "tongyi"], "copilot": ["copilot", "bing"],
    "manus": ["manus"], "devv": ["devv"], "vercel_v0": ["vercel_v0", "v0"],
    "doubao": ["doubao", "豆包"], "zai": ["z.ai", "zai", "glm", "zhipu"]
}
CONFIG_TO_MODEL = {
    "chatgpt":"chatgpt", "claude":"claude", "gemini":"gemini", "grok":"grok", "perplexity":"perplexity",
    "grok_in_x":"grok", "deepseek":"deepseek", "kimi":"kimi", "qwen":"qwen",
    "copilot":"copilot", "manus":"manus", "devv":"devv", "doubao":"doubao",
    "vercel_v0":"vercel_v0", "zai":"zai"
}
SOURCES = [
    {"dataset":"allenai/WildChat-4.8M","configs":["default"],"gated":False,"kind":"record","license":"ODC-BY-1.0"},
    {"dataset":"NAIST-SE/DevGPT v10","configs":["default"],"gated":False,"kind":"record","license":"CC-BY-4.0"},
]
LICENSE_ALLOWLIST = {"ODC-BY-1.0","CC-BY-4.0","CC-BY-3.0","CC-BY-NC-4.0","MIT","APACHE-2.0","CC0-1.0","PUBLIC-DOMAIN"}
CODE_EXT = {"html":"html","htm":"html","svg":"svg","js":"js","javascript":"js","jsx":"jsx","ts":"ts","tsx":"tsx","py":"py","python":"py","sql":"sql","json":"json","css":"css","md":"md","markdown":"md","sh":"sh","bash":"sh","yaml":"yml","yml":"yml","xml":"xml","java":"java","go":"go","rs":"rs"}
REDACTION_RE = re.compile(r"<\s*(?:REDACTED|PII|PERSON|EMAIL|PHONE|IP_ADDRESS)\s*>", re.I)
# Reject a whole source conversation if it contains likely live credentials.
# Never mask a secret and republish the remaining transcript.
SECRET_PATTERNS = [
    re.compile(r"(?<![A-Za-z0-9])sk-(?:(?:proj|svcacct)-)?[A-Za-z0-9_-]{24,}"),
    re.compile(r"(?i)(?<![A-Za-z0-9])(?:mfa\\.)?[A-Za-z0-9_-]{20,}\\.[A-Za-z0-9_-]{6,}\\.[A-Za-z0-9_-]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9_]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{35,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bCFPAT-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)\b(?:OPENAI|ANTHROPIC|GEMINI|AWS|GITHUB|STRIPE|SLACK|META|FACEBOOK|INSTAGRAM)_?(?:API_)?KEY\s*[:=]\s*['\"]?[^\s'\"]{16,}"),
    re.compile(r"\bIGQV[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bEAA[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bIG[A-Z0-9]{30,}\b"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"(?i)\b(?:access_token|client_secret|refresh_token)\s*[:=]\s*['\"]?[A-Za-z0-9._~+/-]{20,}"),
    re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+[A-Za-z0-9._~+/-]{24,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bIG[A-Za-z0-9_-]{28,}\b"),
    re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{25,110}(?![A-Za-z0-9_-])"),
    re.compile(r"\bEA[A-Z]{1,3}[A-Za-z0-9_-]{28,}\b"),
    re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9_-]{40,}(?![A-Za-z0-9]))(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{40,}\b")
]
FENCE = chr(96) * 3
FENCE_RE = re.compile(re.escape(FENCE) + r"([A-Za-z0-9_+.-]*)\s*\n([\s\S]*?)" + re.escape(FENCE))
GREETING_RE = re.compile(r"^(?:hi|hello|hey|hiya|مرحبا|أهلا|اهلا|السلام عليكم)[.!\s]*$", re.I)
NONCOMMERCIAL = os.getenv("ALLOW_NONCOMMERCIAL_REPUBLISH", "false").lower() == "true"
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
MAX_SCAN_ROWS = int(os.getenv("MAX_SCAN_ROWS_PER_CONFIG", "50000"))
MAX_OUTPUT_PER_MODEL = int(os.getenv("MAX_OUTPUT_PER_MODEL", "5000"))
MAX_ARCHIVE_RECORDS = int(os.getenv("MAX_ARCHIVE_RECORDS", "20000"))
MAX_PROJECT_PAGES = int(os.getenv("MAX_PROJECT_PAGES", "1000"))
MIN_QUALITY = int(os.getenv("MIN_QUALITY_SCORE", "45"))
BATCH_SIZE = int(os.getenv("PARQUET_BATCH_SIZE", "512"))
HEADERS = {"User-Agent":"OpenArchive-ETL/1.0"}
if HF_TOKEN:
    HEADERS["Authorization"] = "Bearer " + HF_TOKEN
SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    text = str(value)
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED_SECRET]", text)
    text = re.sub(r"(?i)\b(?:mfa\.)?[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{20,}\b", "[REDACTED_SECRET]", text)
    text = re.sub(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", "[REDACTED_PRIVATE_KEY]", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_jsonish(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text.startswith(("[", "{")):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return value
    return value


def pick(row: dict, *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def message_from(item: Any) -> dict | None:
    if isinstance(item, str):
        return {"role":"user", "content":item.strip()}
    if not isinstance(item, dict):
        return None
    role = clean_text(pick(item,"role","speaker","author_role","from","sender","type") or "unknown").lower()
    content = pick(item,"content","text","plain_text","message","value")
    if content is None:
        return None
    if isinstance(content,(dict,list)):
        content = json.dumps(content,ensure_ascii=False)
    if role in ("human","prompter","user","customer"):
        role = "user"
    elif role in ("assistant","bot","model","gpt","chatbot"):
        role = "assistant"
    return {"role":role,"content":str(content).strip()}


def normalize_message_list(value: Any) -> list[dict]:
    value = parse_jsonish(value)
    if isinstance(value,dict):
        value = value.get("messages") or value.get("conversation") or value.get("turns") or []
    if not isinstance(value,list):
        return []
    return [msg for item in value if (msg := message_from(item)) and msg["content"]]


def extract_flat_messages(rows: list[dict]) -> list[dict]:
    def order(row: dict):
        try:
            return int(pick(row,"message_index","turn","index","sequence") or 0)
        except (TypeError,ValueError):
            return 0
    result = []
    for row in sorted(rows,key=order):
        item = message_from({"role":pick(row,"role","speaker","author_role") or "unknown",
                             "content":pick(row,"plain_text","content","text","message")})
        if item and item["content"]:
            result.append(item)
    return result


def resolve_model(row: dict, config: str, dataset: str) -> str | None:
    if config in CONFIG_TO_MODEL and config != "default":
        return CONFIG_TO_MODEL[config]
    values = []
    for key in ("model","model_name","platform","model_id"):
        if row.get(key):
            values.append(clean_text(row[key]).lower())
    sources = parse_jsonish(row.get("sources"))
    if isinstance(sources,list):
        for source in sources:
            if isinstance(source,dict):
                for key in ("model","platform","model_name"):
                    if source.get(key):
                        values.append(clean_text(source[key]).lower())
    if dataset == "allenai/WildChat-4.8M" and row.get("model"):
        return "chatgpt"
    for value in values:
        normal = re.sub(r"[^a-z0-9.]+"," ",value).strip()
        for model,aliases in MODELS.items():
            if any(alias in normal for alias in aliases):
                return model
    return None


def source_license(row: dict, dataset: str, default: str) -> tuple[str,str|None,str]:
    sources = parse_jsonish(row.get("sources"))
    candidates = []
    if isinstance(sources,list):
        candidates.extend(item for item in sources if isinstance(item,dict))
    elif isinstance(sources,dict):
        candidates.append(sources)
    licenses = [clean_text(item.get("license")) for item in candidates if item.get("license")]
    value = licenses[0] if licenses else clean_text(row.get("license") or default)
    license_url = next((clean_text(item.get("license_url")) for item in candidates if item.get("license_url")),None)
    attribution = next((clean_text(item.get("dataset") or item.get("source") or item.get("name")) for item in candidates if item.get("dataset") or item.get("source") or item.get("name")),dataset)
    canonical = value.upper().replace(" ","-").replace("_","-")
    canonical = canonical.replace("CC-BY-NC4.0","CC-BY-NC-4.0").replace("CC-BY4.0","CC-BY-4.0")
    return canonical,license_url,attribution


def license_publishable(value: str, dataset: str) -> bool:
    normalized = value.upper().replace(" ","-").replace("_","-")
    if normalized not in LICENSE_ALLOWLIST:
        return False
    if normalized == "CC-BY-NC-4.0" or dataset == "TheChatArchive/TCA-004":
        return NONCOMMERCIAL
    return True


def all_text(messages: list[dict]) -> str:
    return "\n".join(item["content"] for item in messages)

def contains_credentials(messages: list[dict]) -> bool:
    combined = all_text(messages)
    if any(pattern.search(combined) for pattern in SECRET_PATTERNS):
        return True
    has_secret_context = bool(re.search(r"(?i)\b(?:access[\s_-]?token|api[\s_-]?key|app[\s_-]?secret|client[\s_-]?secret|refresh[\s_-]?token|bearer|authorization|password)\b", combined))
    has_opaque_value = bool(re.search(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9_-]{24,}(?![A-Za-z0-9]))(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{24,}", combined))
    return has_secret_context and has_opaque_value


def extract_artifacts(messages: list[dict]) -> tuple[list[dict],int]:
    text = all_text(messages)
    blocks = list(FENCE_RE.finditer(text))
    artifacts = []
    for index,match in enumerate(blocks,1):
        language = (match.group(1) or "txt").lower()
        extension = CODE_EXT.get(language,language if re.fullmatch(r"[a-z0-9]{1,8}",language) else "txt")
        content = match.group(2).strip()
        if len(content) < 40 or (len(content.splitlines()) < 3 and len(content) < 160):
            continue
        stem = re.sub(r"[^a-z0-9]+","-",unidecode(content.splitlines()[0]).lower()).strip("-")[:28] or f"artifact-{index}"
        artifacts.append({"filename":f"{stem}-{index}.{extension}","language":language,"content":content})
    return artifacts,len(blocks)


def make_title(messages: list[dict]) -> str:
    prompt = next((m["content"] for m in messages if m["role"]=="user" and m["content"].strip()),"")
    prompt = re.sub(FENCE + r"[\s\S]*?" + FENCE,"",prompt)
    return re.sub(r"\s+"," ",prompt).strip()[:110].rstrip(" .,:;—-")


def make_summary(messages: list[dict]) -> str:
    first_user = next((m["content"] for m in messages if m["role"]=="user"),"")
    first_assistant = next((m["content"] for m in messages if m["role"]=="assistant"),"")
    text = re.sub(FENCE + r"[\s\S]*?" + FENCE," ",first_user + " " + first_assistant)
    text = re.sub(r"https?://\S+","",text)
    return re.sub(r"\s+"," ",text).strip()[:280]


def slugify(title: str, hash_value: str) -> str:
    value = re.sub(r"[^a-z0-9]+","-",unidecode(title).lower()).strip("-")[:68].strip("-")
    return (value or "conversation") + "-" + hash_value[:8]


def redaction_ratio(messages: list[dict]) -> float:
    words = max(1,sum(len(m["content"].split()) for m in messages))
    count = sum(len(REDACTION_RE.findall(m["content"])) for m in messages)
    return round(count / words,6)


def workflow_complete(messages: list[dict], artifacts: list[dict]) -> bool:
    if len(messages) < 6 or not artifacts:
        return False
    first_user = next((m["content"].lower() for m in messages if m["role"]=="user"),"")
    request = bool(re.search(r"\b(build|create|implement|develop|design|fix|write|make|أنشئ|ابن|طور|صمم|أصلح|اكتب)\b",first_user))
    refinement = any(m["role"]=="user" for m in messages[2:])
    implementation = any(m["role"]=="assistant" and (len(m["content"])>120 or FENCE in m["content"]) for m in messages[1:])
    final_answer = next((m["content"].lower() for m in reversed(messages) if m["role"]=="assistant"),"")
    outcome = bool(re.search(r"\b(done|complete|implemented|fixed|created|built|result|final|جاهز|تم|اكتمل|أنجزت)\b",final_answer))
    return request and refinement and implementation and outcome


def score_quality(messages: list[dict], title: str, summary: str, artifacts: list[dict], block_count: int, redacted: float) -> tuple[int,bool]:
    score = 0
    score += 30 if block_count >= 2 or len(artifacts) >= 2 else (15 if block_count or artifacts else 0)
    score += 20 if 6 <= len(messages) <= 40 else (10 if 4 <= len(messages) <= 60 else 0)
    complete = workflow_complete(messages,artifacts)
    score += 20 if complete else 0
    score += 15 if len(title)>=12 and len(summary)>=80 else (7 if title and summary else 0)
    score += 15 if redacted<=0.01 else (10 if redacted<=0.05 else (5 if redacted<=0.15 else 0))
    score = min(100,score)
    if messages and messages[0]["role"]=="user" and GREETING_RE.fullmatch(messages[0]["content"].strip()):
        score = max(0,score-35)
    return score,complete


def tags_for(messages: list[dict], completed: bool) -> list[str]:
    text = all_text(messages).lower()
    tags = []
    if completed: tags.append("completed-project")
    if re.search(r"\b(html|css|javascript|typescript|react|vue|next.js|frontend|ui|ux|interface|design|تصميم|واجهة)\b",text):
        tags.append("design-frontend")
    if re.search(r"\b(python|javascript|typescript|java|sql|api|backend|code|debug|function|class|برمجة|كود)\b",text):
        tags.append("programming")
    if re.search(r"\b(research|analysis|compare|study|paper|بحث|تحليل|دراسة)\b",text):
        tags.append("research-analysis")
    if re.search(r"\b(prompt|system prompt|instruction|engineering|هندسة أوامر|تعليمات)\b",text):
        tags.append("prompt-engineering")
    return list(dict.fromkeys(tags or ["general"]))


def source_url_for(row: dict,dataset: str) -> str|None:
    for key in ("url","source_url","share_url","permalink"):
        value = row.get(key)
        if isinstance(value,str) and value.startswith("https://"):
            return value
    sources = parse_jsonish(row.get("sources"))
    if isinstance(sources,list):
        for item in sources:
            if isinstance(item,dict):
                value = item.get("source_url")
                if isinstance(value,str) and value.startswith("https://"):
                    return value
    return None


def updated_at(row: dict) -> str|None:
    value = pick(row,"updated_at","created_at","timestamp","date","created")
    if value is None: return None
    if hasattr(value,"isoformat"): return value.isoformat()
    if isinstance(value,(int,float)):
        try:
            seconds = value/1000 if value>10_000_000_000 else value
            return datetime.fromtimestamp(seconds,timezone.utc).isoformat().replace("+00:00","Z")
        except (OverflowError,OSError,ValueError): return None
    text = clean_text(value)
    return text or None


def to_record(row: dict,dataset: str,config: str,source_meta: dict) -> tuple[dict|None,str]:
    model = CONFIG_TO_MODEL.get(config) if config!="default" else resolve_model(row,config,dataset)
    if not model: return None,"unmapped_model"
    license_value,license_url,attribution = source_license(row,dataset,source_meta["license"])
    if not license_publishable(license_value,dataset): return None,"license_excluded"
    messages = normalize_message_list(pick(row,"messages","conversation","turns","chat"))
    if not messages and isinstance(row.get("_grouped_rows"),list):
        messages = extract_flat_messages(row["_grouped_rows"])
    if not messages: messages = extract_flat_messages([row])
    messages = [m for m in messages if m["role"] in ("user","assistant") and m["content"].strip()]
    if not messages: return None,"no_messages"
    if contains_credentials(messages): return None,"credential_or_secret_detected"
    first_user = next((m["content"].strip() for m in messages if m["role"]=="user"),"")
    if not first_user or GREETING_RE.fullmatch(first_user): return None,"greeting_or_empty"
    title,summary = make_title(messages),make_summary(messages)
    if len(title)<8 or len(summary)<40: return None,"thin_content"
    redacted = redaction_ratio(messages)
    if redacted>0.15: return None,"redacted_over_15_percent"
    artifacts,block_count = extract_artifacts(messages)
    score,complete = score_quality(messages,title,summary,artifacts,block_count,redacted)
    if score<MIN_QUALITY: return None,"below_quality_floor"
    completed = bool(complete and score>=70 and artifacts)
    tags = tags_for(messages,completed)
    source_url = source_url_for(row,dataset)
    identity = "\n".join(m["role"] + ":" + re.sub(r"\s+"," ",m["content"]).strip().lower() for m in messages)
    content_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    language = clean_text(pick(row,"language","lang") or "und").lower()
    if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})?",language): language="und"
    return {
        "id":"oa-"+content_hash[:20],"slug":slugify(title,content_hash),"model":model,
        "source":dataset,"source_url":source_url,
        "source_record_id":clean_text(pick(row,"conversation_id","id","row_id")) or None,
        "title":title,"summary":summary,"language":language,"tags":tags,
        "message_count":len(messages),"code_block_count":block_count,"has_artifacts":bool(artifacts),
        "artifacts":artifacts,"redacted_ratio":redacted,"quality_score":score,
        "is_completed_project":completed,"content_hash":content_hash,"updated_at":updated_at(row),
        "messages":messages,"license":license_value,"is_non_commercial":(license_value == "CC-BY-NC-4.0" or dataset == "TheChatArchive/TCA-004"),"license_url":license_url,
        "attribution":attribution,"also_seen_in":[]
    },"accepted"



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
_original_message_from = etl.message_from
def message_from_with_redaction(item: Any):
    message = _original_message_from(item)
    if message:
        message["content"] = redact_text(message.get("content", ""))
    return message
# Messages are sanitized before record creation, so keep the conversation rather than dropping it.

_original_source_url_for = etl.source_url_for
def safe_source_url_for(row: dict, dataset: str):
    url = _original_source_url_for(row, dataset)
    if not url:
        return None
    clean = redact_text(url)
    return clean if clean.startswith("https://") else None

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


def get_parquet_files(dataset: str,config: str,gated: bool) -> list[dict]:
    if dataset == DEV_DATASET:
        return [{"filename":"DevGPT.zip (HTTP Range)","url":"devgpt-v10://stream"}]
    if gated and not HF_TOKEN:
        raise PermissionError("HF_TOKEN secret is required for the gated dataset")
    response = SESSION.get(API+"/parquet",params={"dataset":dataset},timeout=(20,90))
    response.raise_for_status()
    payload = response.json()
    return [item for item in payload.get("parquet_files",[]) if item.get("config")==config and item.get("split")=="train"]


def iter_parquet_rows(url: str,limit: int) -> Iterable[dict]:
    if url == "devgpt-v10://stream":
        yield from iter_devgpt_rows(limit)
        return
    storage = {"headers":HEADERS,"block_size":8*1024*1024,"cache_type":"readahead"}
    with fsspec.open(url,"rb",**storage) as stream:
        parquet = pq.ParquetFile(stream)
        scanned = 0
        for batch in parquet.iter_batches(batch_size=BATCH_SIZE):
            for row in batch.to_pylist():
                yield row
                scanned += 1
                if scanned>=limit: return


def conversation_rows(rows: Iterable[dict],kind: str) -> Iterable[dict]:
    groups: dict[str,list[dict]] = defaultdict(list)
    for row in rows:
        if normalize_message_list(pick(row,"messages","conversation","turns","chat")):
            yield row
            continue
        if pick(row,"plain_text","content","text","message") is None: continue
        key_field = "url" if kind=="url-group" else "conversation_id"
        key = clean_text(row.get(key_field) or row.get("id") or "")
        if key: groups[key].append(row)
    for key,items in groups.items():
        merged = dict(items[0])
        merged["_grouped_rows"] = items
        merged["url" if kind=="url-group" else "conversation_id"] = key
        yield merged


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True,exist_ok=True)
    source_stats = {}
    candidates = []

    for meta in SOURCES:
        dataset = meta["dataset"]
        stats = {"status":"pending","configs":{},"scanned_rows":0,"parquet_files":0}
        if not NONCOMMERCIAL and (meta["license"] == "CC-BY-NC-4.0" or dataset == "TheChatArchive/TCA-004"):
            stats["status"] = "skipped_noncommercial_policy"
            source_stats[dataset] = stats
            print(f"SKIP_SOURCE dataset={dataset} reason=non_commercial_license_policy_disabled", flush=True)
            continue
        if meta["gated"] and not HF_TOKEN:
            stats["status"]="skipped_missing_hf_token"
            source_stats[dataset]=stats
            print(f"SKIP_SOURCE dataset={dataset} reason=HF_TOKEN_missing",flush=True)
            continue
        for config in meta["configs"]:
            config_stats = {"status":"pending","rows_scanned":0,"conversations_accepted":0,"rejected":{},"files":[]}
            try:
                files = get_parquet_files(dataset,config,meta["gated"])
                if not files:
                    config_stats["status"]="no_parquet_export"
                    stats["configs"][config]=config_stats
                    print(f"NO_PARQUET dataset={dataset} config={config}",flush=True)
                    continue
                stats["parquet_files"] += len(files)
                config_stats["files"] = [item.get("filename") for item in files]
                raw_rows = []
                scanned = 0
                for item in files:
                    remaining = MAX_SCAN_ROWS-scanned
                    if remaining<=0: break
                    if item.get("url"):
                        part = list(iter_parquet_rows(item["url"],remaining))
                        scanned += len(part)
                        raw_rows.extend(part)
                config_stats["rows_scanned"]=scanned
                stats["scanned_rows"] += scanned
                accepted = []
                for raw in conversation_rows(raw_rows,meta["kind"]):
                    record,reason = to_record(raw,dataset,config,meta)
                    if record: accepted.append(record)
                    else: config_stats["rejected"][reason]=config_stats["rejected"].get(reason,0)+1
                config_stats["conversations_accepted"]=len(accepted)
                config_stats["status"]="ok" if scanned else "empty"
                candidates.extend(accepted)
                print(f"PARQUET_CONFIG_OK dataset={dataset} config={config} rows={scanned} accepted={len(accepted)}",flush=True)
            except Exception as error:
                config_stats["status"]="unavailable"
                config_stats["error"]=str(error)[:500]
                print(f"PARQUET_CONFIG_UNAVAILABLE dataset={dataset} config={config}: {error}",flush=True)
            stats["configs"][config]=config_stats
        statuses = [item["status"] for item in stats["configs"].values()]
        stats["status"] = "ok" if any(s=="ok" for s in statuses) and not any(s=="unavailable" for s in statuses) else ("partial" if any(s=="ok" for s in statuses) else "unavailable")
        source_stats[dataset]=stats

    dedup: dict[str,dict] = {}
    for record in candidates:
        key = record["content_hash"]
        old = dedup.get(key)
        if old is None:
            dedup[key]=record
        else:
            preferred = record if record["quality_score"]>old["quality_score"] else old
            alternate = old if preferred is record else record
            preferred["also_seen_in"] = list(dict.fromkeys(preferred.get("also_seen_in",[])+[alternate["source"]]))
            dedup[key]=preferred

    by_model: dict[str,list[dict]] = defaultdict(list)
    ranked = sorted(dedup.values(),key=lambda r:(r["quality_score"],r["is_completed_project"],r["updated_at"] or ""),reverse=True)
    for record in ranked:
        if len(by_model[record["model"]])<MAX_OUTPUT_PER_MODEL:
            by_model[record["model"]].append(record)
    selected = sorted([item for group in by_model.values() for item in group],
                      key=lambda r:(r["quality_score"],r["is_completed_project"],r["updated_at"] or ""),reverse=True)[:MAX_ARCHIVE_RECORDS]

    chunks: dict[tuple[str,str],list[dict]] = defaultdict(list)
    for record in selected:
        primary_tag = "completed-project" if record["is_completed_project"] else next((t for t in record["tags"] if t!="completed-project"),"general")
        chunks[(record["model"],primary_tag)].append(record)
    chunk_count = 0
    for (model,tag),items in chunks.items():
        folder = OUT/"chunks"/model/tag
        folder.mkdir(parents=True,exist_ok=True)
        for index in range(0,len(items),250):
            target = folder/f"part-{index//250+1:04d}.json"
            target.write_text(json.dumps(items[index:index+250],ensure_ascii=False,separators=(",",":")),encoding="utf-8")
            chunk_count += 1

    completed = [r for r in selected if r["is_completed_project"]]
    by_source = defaultdict(int)
    by_model_count = defaultdict(int)
    for record in selected:
        by_source[record["source"]]+=1
        by_model_count[record["model"]]+=1
    manifest = {
        "schema_version":"1.0.0","generated_at":datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"),
        "sync_status":"complete" if all(item["status"] in ("ok","skipped_missing_hf_token","skipped_noncommercial_policy") for item in source_stats.values()) else "partial",
        "noncommercial_republish_enabled":NONCOMMERCIAL,
        "counts":{"indexed_conversations":len(selected),"unique_content_hashes":len({r["content_hash"] for r in selected}),
                  "completed_projects":len(completed),"seo_project_pages":min(MAX_PROJECT_PAGES,len(completed)),
                  "chunks":chunk_count,"by_source":dict(sorted(by_source.items())),"by_model":dict(sorted(by_model_count.items()))},
        "quality":{"minimum_score":MIN_QUALITY,"max_per_model":MAX_OUTPUT_PER_MODEL,"max_archive_records":MAX_ARCHIVE_RECORDS,
                   "max_project_pages":MAX_PROJECT_PAGES,"average_score":round(sum(r["quality_score"] for r in selected)/len(selected),2) if selected else None},
        "sources":source_stats,
        "limits":{"max_scan_rows_per_config":MAX_SCAN_ROWS,"batch_size":BATCH_SIZE,
                  "note":"Counts describe rows actually read and records accepted in this run; they are not dataset-card totals."}
    }
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("SYNC_MANIFEST "+json.dumps(manifest["counts"],ensure_ascii=False),flush=True)
    print(f"SYNC_FINISHED records={len(selected)} completed_projects={len(completed)} chunks={chunk_count}",flush=True)


if __name__=="__main__":
    main()
