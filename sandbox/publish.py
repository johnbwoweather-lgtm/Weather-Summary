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

# After an hourly run that redraws only some maps, bring every other map across unchanged, in the usual order.
if st.get("only"):
    for k, m in prev.items():
        if k not in st["maps"] and os.path.exists(f"{old}/{k}.png"):
            shutil.copy(f"{old}/{k}.png", f"{new}/{k}.png"); st["maps"][k] = m
    st["maps"] = {k: st["maps"][k] for k in [*st["order"], *st["maps"]] if k in st["maps"]}

# Animated loops. Made from the maps drawn in this run; otherwise the previous loop is kept.
LOOPS = [("loop_jet", "Jet Stream", "U.S. jet stream, 7-day loop", "Build U.S. loop", [f"jet{n}" for n in range(1, 8)]),
         ("loop_jetna", "Jet Stream", "North America jet stream, 7-day loop", "Build North America loop", [f"jetna{n}" for n in range(1, 8)]),
         ("loop_pattern", "Jet Stream", "Jet stream pattern, 12-day loop", "Build 12-day pattern loop", [f"pattern{n}" for n in range(1, 13)]),
         ("loop_rain", "Rain", "Rainfall total, 7-day loop", "Build rainfall loop", [f"qpf{n}" for n in range(1, 8)]),
         ("loop_snow", "Snow", "Snowfall total, 7-day loop", "Build snowfall loop", [f"snowsum{n}" for n in range(1, 8)])]
st["columns"] = {"Jet Stream": 2, "Rain": 2}          # U.S. on the left, North America on the right; totals left, departures right
old_loops = {}
try:
    old_loops = {x["key"]: x for x in json.load(open(f"{old}/status.json")).get("loops", [])}
except Exception:
    pass
st["loops"] = []
for key, section, title, button, frames in LOOPS:
    if all(st["maps"].get(k, {}).get("ok") for k in frames) and not st.get("only"):
        from PIL import Image
        ims = [Image.open(f"{new}/{k}.png").convert("RGB").resize((1280, 720), Image.LANCZOS) for k in frames]
        sheet = Image.new("RGB", (1280, 720 * len(ims)))                  # one palette for all days, so colors don't flicker
        for i, im in enumerate(ims):
            sheet.paste(im, (0, 720 * i))
        pal = sheet.quantize(200, method=Image.MEDIANCUT)
        ims = [im.quantize(palette=pal, dither=Image.NONE) for im in ims]
        ims[0].save(f"{new}/{key}.gif", save_all=True, append_images=ims[1:], duration=[750] * (len(ims) - 1) + [1500], loop=0, disposal=1)
        files = ["gif"]
        try:                                                             # video and PowerPoint copies with Start/Stop controls
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))
            import loop_ppt
            ms = loop_ppt.make_mp4([f"{new}/{k}.png" for k in frames], f"{new}/{key}.mp4"); files.append("mp4")
            loop_ppt.make_pptx(f"{new}/{key}.mp4", f"{new}/{frames[0]}.png", title, ms, f"{new}/{key}.pptx"); files.append("pptx")
        except Exception as e:
            print(f"::warning::{key}: no video or PowerPoint copy this time ({e})")
        st["loops"].append({"key": key, "section": section, "title": title, "button": button, "frames": frames, "files": files, "updated": st["built"]})
    elif key in old_loops and os.path.exists(f"{old}/{key}.gif"):
        for x in old_loops[key].get("files", ["gif"]):
            if os.path.exists(f"{old}/{key}.{x}"):
                shutil.copy(f"{old}/{key}.{x}", f"{new}/{key}.{x}")
        st["loops"].append(old_loops[key])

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

# Live pictures from other organizations. The page loads them from their own sites; nothing is copied here.
MESO = "https://data.mesonet.org/data/public/noaa/metar/maps/realtime/latest."
for k, title, pic, who, site in (("ext_tair", "Air temperature", MESO + "tair.png", "Oklahoma Mesonet", "https://www.mesonet.org"), ("ext_tdew", "Dew point", MESO + "tdew.png", "Oklahoma Mesonet", "https://www.mesonet.org"),
                                 ("ext_wind", "Wind speed", MESO + "winds.png", "Oklahoma Mesonet", "https://www.mesonet.org"), ("ext_tapp", "Wind chill / heat index", MESO + "tapp.png", "Oklahoma Mesonet", "https://www.mesonet.org"),
                                 ("ext_tdept", "Temperature departure, past 7 days", "https://hprcc.unl.edu/products/maps/acis/7dTDeptUS.png", "High Plains Regional Climate Center", "https://hprcc.unl.edu")):
    st["maps"][k] = {"section": "Now", "group": "Live maps from other sources", "title": title, "source": who, "site": site, "url": pic, "also": [], "ok": True, "updated": None}
json.dump(st, open(f"{new}/status.json", "w"), indent=1)
