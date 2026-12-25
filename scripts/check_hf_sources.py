#!/usr/bin/env python3
"""Smoke-test only the currently allowlisted public Hugging Face source."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://datasets-server.huggingface.co"
DATASET = "allenai/WildChat-4.8M"

def get_json(path, params):
    url = API + path + "?" + urlencode(params)
    request = Request(url, headers={"Accept":"application/json","User-Agent":"OpenArchive-ETL/2.0"})
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read())

def main():
    payload = get_json("/splits", {"dataset":DATASET})
    splits = payload.get("splits") or []
    if not any(row.get("config")=="default" and row.get("split")=="train" for row in splits):
        raise SystemExit("WildChat default/train split is unavailable.")
    rows = get_json("/rows", {"dataset":DATASET,"config":"default","split":"train","offset":0,"length":1})
    if not rows.get("rows"):
        raise SystemExit("WildChat returned no sample rows.")
    print("ALLOWLIST_SOURCE_OK dataset="+DATASET+" config=default split=train sample_rows=1")

if __name__ == "__main__":
    main()
