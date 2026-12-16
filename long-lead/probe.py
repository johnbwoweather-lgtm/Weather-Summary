"""Temporary: list the NMME files on the data server."""
import re, urllib.request
B = "http://thredds.northwestknowledge.net:8080/thredds/"
C = B + "catalog/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/bcsd-nmme/"
def get(u):
    try: return urllib.request.urlopen(u, timeout=60).read().decode("utf8", "replace")
    except Exception as e: print("ERR", u, e); return ""
paths = []
def walk(d, depth=0):
    h = get(C + d + "catalog.html")
    rows = re.findall(r"<a href='([^']+)'><tt>([^<]+)</tt></a></td>\s*<td align='right'><tt>([^<]*)</tt></td>\s*<td align='right'><tt>([^<]*)", h)
    print("==", d, len(rows))
    show = rows if len(rows) < 90 else rows[:45] + rows[-45:]
    for a, n, s, m in show: print("  ", n, s.replace("&nbsp;", ""), m)
    for a, n, s, m in rows:
        if n.endswith(".nc"): paths.append(d + n)
        if a.endswith("/catalog.html") and depth < 2 and len(rows) < 30: walk(d + a[:-12], depth + 1)
for d in ("monthlyForecasts/", "dailyForecasts/", "maps/"): walk(d)
done = set()
for p in paths:
    k = re.sub(r"\d+", "", p)
    if k in done or len(done) > 14: continue
    done.add(k)
    print("DDS", p, get(B + "dodsC/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/bcsd-nmme/" + p + ".dds")[:700])
