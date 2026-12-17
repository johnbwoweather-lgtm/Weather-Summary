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

# The two weekly TV-style maps are made by a separate task and saved in this repository; show them on the Forecast tab.
import urllib.request
for k, f, title in (("week_ahead", "map_forecast.png", "This week's significant weather"), ("week_past", "map_tv.png", "Last week's significant weather")):
    if not os.path.exists(f):
        print(f"::warning::{f} is missing, so it was left off the page"); continue
    shutil.copy(f, f"{new}/{k}.png"); when = None
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/commits?path={f}&per_page=1", headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
        when = json.load(urllib.request.urlopen(req, timeout=30))[0]["commit"]["committer"]["date"]
    except Exception as e:
        print(f"::warning::Couldn't look up when {f} was made: {e}")
    st["maps"][k] = {"section": "Forecast", "title": title, "source": "NWS reports and forecasts, news coverage", "also": [], "ok": True, "updated": when}
json.dump(st, open(f"{new}/status.json", "w"), indent=1)
