#!/usr/bin/env python3
import ast, re
from pathlib import Path
source=Path(__file__).resolve().parent / "sync.py"
tree=ast.parse(source.read_text(encoding="utf-8"))
patterns=None
for node in tree.body:
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="SECRET_PATTERNS" for t in node.targets):
  patterns=[re.compile(ast.literal_eval(call.args[0])) for call in node.value.elts]
  break
assert patterns

def detected(value): return any(p.search(value) for p in patterns)

discord="A"*24+"."+"B"*6+"."+"C"*27
cases=["sk-"+"x"*32,"ghp_"+"x"*40,"github_pat_"+"x"*45,"AKIA"+"A"*16,"CFPAT-"+"c"*48,"AIza"+"a"*35,"xoxb-"+"a-"*10,"sk_live_"+"x"*24,"OPENAI_API_KEY="+"x"*24,"-----BEGIN PRIVATE KEY-----","IGQV"+"a"*40,"EAAJ"+"B"*40,"ya29."+"q"*30,"GOCSPX-"+"x"*30,"access_token="+"t"*30,"Authorization: Bearer "+"b"*32,"eyJ"+"a"*12+"."+"b"*12+"."+"c"*12,"Instagram access token: "+"aB9_"*12,discord]
for sample in cases: assert detected(sample),"not detected: "+sample[:10]
for benign in ["api_key_validator is a function name","The variable OPENAI_API_KEY is loaded from the environment.","A token can be used to authenticate, but no value is shown."]:
 assert not detected(benign),"false positive: "+benign
print("Static credential detector checks passed.")
