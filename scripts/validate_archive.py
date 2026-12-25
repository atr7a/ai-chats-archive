#!/usr/bin/env python3
"""Validate archive schema, hashes, source/model counts, SEO pages and sitemap."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"
ARCH=SITE/"data"/"archive"
BASE="https://ai-chats-archive.vercel.app"
REQUIRED={"id","slug","model","source","source_url","title","summary","language","tags","message_count","code_block_count","has_artifacts","redacted_ratio","quality_score","is_completed_project","content_hash","updated_at","messages","license","attribution"}

def die(message):
    raise SystemExit(message)

def main():
    manifest_path=ARCH/"manifest.json"
    if not manifest_path.exists():
        die("Missing archive manifest. Run scripts/etl/sync.py first.")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks=sorted((ARCH/"chunks").rglob("*.json")) if (ARCH/"chunks").exists() else []
    records=[]
    for file in chunks:
        rows=json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(rows,list): die("Chunk must be a JSON array: "+str(file))
        records.extend(rows)
    hashes=set();ids=set();slugs=set();by_source={};by_model={}
    for r in records:
        missing=REQUIRED-set(r)
        if missing: die("Missing schema fields on "+str(r.get("id"))+": "+str(sorted(missing)))
        for key in ("id","slug","model","source","title","summary","license","attribution"):
            if not isinstance(r[key],str) or not r[key].strip(): die("Invalid non-empty string "+key+" on "+str(r.get("id")))
        h=r["content_hash"]
        if not re.fullmatch(r"[a-f0-9]{64}",h): die("Invalid SHA-256 content_hash: "+r["id"])
        if h in hashes: die("Duplicate content_hash: "+h)
        if r["id"] in ids or r["slug"] in slugs: die("Duplicate id or slug: "+r["id"])
        hashes.add(h);ids.add(r["id"]);slugs.add(r["slug"])
        if not isinstance(r["messages"],list) or not r["messages"] or len(r["messages"])!=r["message_count"]: die("message_count mismatch: "+r["id"])
        if not 0<=int(r["quality_score"])<=100: die("quality_score outside 0..100: "+r["id"])
        if not 0<=float(r["redacted_ratio"])<=1: die("redacted_ratio outside 0..1: "+r["id"])
        if r["source_url"] is not None and not str(r["source_url"]).startswith("https://"): die("Unsafe source_url: "+r["id"])
        if bool(r["has_artifacts"])!=bool(r.get("artifacts")): die("has_artifacts mismatch: "+r["id"])
        if r["is_completed_project"] and (r["quality_score"]<70 or not r.get("artifacts")): die("Completed-project threshold violation: "+r["id"])
        by_source[r["source"]]=by_source.get(r["source"],0)+1
        by_model[r["model"]]=by_model.get(r["model"],0)+1
    counts=manifest.get("counts",{})
    if counts.get("indexed_conversations")!=len(records): die("manifest indexed_conversations mismatch")
    if counts.get("unique_content_hashes")!=len(hashes): die("manifest unique_content_hashes mismatch")
    completed=sum(bool(r["is_completed_project"]) for r in records)
    if counts.get("completed_projects")!=completed: die("manifest completed_projects mismatch")
    if counts.get("by_source")!=by_source or counts.get("by_model")!=by_model: die("manifest source/model count mismatch")
    for name in ("archive-ui.js","archive-search.js","project-artifacts.js","robots.txt","sitemap.xml"):
        if not (SITE/name).exists(): die("Missing generated site file: "+name)
    robots=(SITE/"robots.txt").read_text(encoding="utf-8")
    if "Sitemap: "+BASE+"/sitemap.xml" not in robots: die("robots.txt sitemap directive mismatch")
    root=ET.parse(SITE/"sitemap.xml").getroot()
    ns={"sm":"http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls=[x.text for x in root.findall(".//sm:loc",ns)]
    if not urls or len(urls)!=len(set(urls)): die("Sitemap must contain unique URLs")
    for url in urls:
        parsed=urlparse(url)
        if parsed.netloc!="ai-chats-archive.vercel.app": die("Unexpected sitemap host: "+str(url))
        rel=parsed.path.strip("/")
        page=SITE/rel/"index.html" if rel else SITE/"index.html"
        if not page.exists(): die("Missing sitemap page: "+str(url))
        html=page.read_text(encoding="utf-8")
        words=len(re.sub(r"<[^>]+>"," ",html).split())
        if words<40: die("Thin indexed page ("+str(words)+" words): "+str(url))
        if 'name="robots" content="noindex' in html: die("noindex page present in sitemap: "+str(url))
        for token in ('<title>','name="description"','rel="canonical"'):
            if token not in html: die("Missing SEO metadata "+token+" on "+str(url))
    for page in SITE.rglob("*.html"):
        html=page.read_text(encoding="utf-8")
        refs=re.findall(r'''(?:href|src)="/([^"#?]*)"''',html)
        for ref in refs:
            if ref in ("","favicon.svg","robots.txt","sitemap.xml"): target=SITE/(ref or "index.html")
            elif ref.endswith((".js",".css",".json",".svg",".png",".webp",".ico",".txt")): target=SITE/ref
            else: target=SITE/ref/"index.html"
            if not target.exists(): die("Broken internal link /"+ref+" in "+str(page.relative_to(SITE)))
    print(json.dumps({"schema_records":len(records),"unique_hashes":len(hashes),"completed_projects":completed,"sitemap_urls":len(urls),"by_source":by_source,"by_model":by_model,"sync_status":manifest.get("sync_status")},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
