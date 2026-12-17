"""Carry the previous copy forward for any map that couldn't be drawn. Usage: publish.py NEW_DIR OLD_DIR"""
import json, os, shutil, sys
new, old = sys.argv[1:3]
st = json.load(open(f"{new}/status.json"))
try:
    prev = json.load(open(f"{old}/status.json"))["maps"]
except Exception:
    prev = {}
for k, m in st["maps"].items():
    if not m["ok"]:
        if os.path.exists(f"{old}/{k}.png"):
            shutil.copy(f"{old}/{k}.png", f"{new}/{k}.png"); m["updated"] = prev.get(k, {}).get("updated"); m["title"] = prev.get(k, {}).get("title", m["title"]); m["kept_previous"] = True
        print(f"::warning::{m['title']}: {m['error']}" + (" (previous map kept)" if m.get("kept_previous") else ""))
json.dump(st, open(f"{new}/status.json", "w"), indent=1)
