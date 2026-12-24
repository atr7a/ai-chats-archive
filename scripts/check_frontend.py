from pathlib import Path
import re
html = Path("site/index.html").read_text(encoding="utf-8")
scripts = re.findall(r"<script>([\\s\\S]*?)</script>", html)
if len(scripts) != 1:
    raise SystemExit(f"Expected one inline application script, found {len(scripts)}")
Path("/tmp/archive-app.js").write_text(scripts[0], encoding="utf-8")
required = ['lang="ar"', 'dir="rtl"', 'TheChatArchive/TCA-004', 'allenai/WildChat-4.8M', 'ShareChat v2', 'sourceUrl', 'license']
missing = [item for item in required if item not in html]
if missing:
    raise SystemExit("Missing expected app markers: " + ", ".join(missing))
print("Frontend integrity checks passed; extracted inline JS to /tmp/archive-app.js")
