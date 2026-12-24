import json, os, re, hashlib
from pathlib import Path
from datasets import load_dataset, get_dataset_config_names
OUT=Path("site/data"); OUT.mkdir(parents=True,exist_ok=True)
TOKEN=os.environ["HF_TOKEN"]; DATASET="sharechat-corpus/ShareChat"
TARGET={"chatgpt":"chatgpt","claude":"claude","gemini":"gemini","grok":"grok","deepseek":"deepseek"}
def clean(v):
    if v is None:return ""
    if isinstance(v,list):return "\n".join(map(str,v))
    return str(v).strip()
def main():
    configs=get_dataset_config_names(DATASET,token=TOKEN)
    mapped={m:next((c for c in configs if c.lower()==m or m in c.lower()),None) for m in TARGET}
    results={m:[] for m in TARGET}
    for model,config in mapped.items():
        if not config:
            print("CONFIG_MISSING",model);continue
        print("LOADING",model,config,flush=True)
        ds=load_dataset(DATASET,config,split="train",token=TOKEN)
        groups={}
        for row in ds:
            platform=clean(row.get("platform")).lower()
            if platform and model not in platform: continue
            cid=clean(row.get("conversation_id"))
            if not cid: continue
            groups.setdefault(cid,[]).append(row)
        for cid,rows in groups.items():
            rows.sort(key=lambda r:int(r.get("message_index") or 0))
            msgs=[]
            for r in rows:
                role=clean(r.get("role")).lower()
                if role not in ("user","llm","assistant","model"):continue
                content=clean(r.get("plain_text"))
                if not content:continue
                thinking=clean(r.get("thinking"))
                code=clean(r.get("code"))
                if thinking:content+="\n\n[Thinking]\n"+thinking
                if code:content+="\n\n[Code]\n"+code
                msgs.append({"role":"user" if role=="user" else "assistant","content":content})
            if len(msgs)<2:continue
            title=next((clean(r.get("title")) for r in rows if clean(r.get("title"))),"محادثة منشورة")
            topic=next((clean(r.get("topic")) for r in rows if clean(r.get("topic"))),"")
            key=hashlib.sha256((model+cid).encode()).hexdigest()[:20]
            results[model].append({"id":key,"title":title,"topic":topic,"model":model,"turns_count":len(msgs),"created_at":"","source_url":"","messages":msgs})
        print("IMPORTED",model,len(results[model]),flush=True)
    total=sum(map(len,results.values()))
    if total==0:raise RuntimeError("No public conversations imported; refusing to publish an empty or fabricated archive.")
    for model,items in results.items():
        (OUT/f"{model}.json").write_text(json.dumps({"items":items},ensure_ascii=False),encoding="utf-8")
    counts={m:len(v) for m,v in results.items()}
    (OUT/"catalog.json").write_text(json.dumps({"counts":counts,"total":total,"source":"ShareChat v2","generated_at":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()},ensure_ascii=False),encoding="utf-8")
    print("SUCCESS_TOTAL",total,counts)
if __name__=="__main__":main()