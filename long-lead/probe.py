"""Temporary: find the data requests behind the Climate Toolbox graphs."""
import re
from playwright.sync_api import sync_playwright
def on_resp(r):
    t = r.request.resource_type
    if t in ("xhr", "fetch", "document", "script"):
        print(f"{r.status} {t} {r.request.method} {r.url}"[:1500], "POST:" + r.request.post_data[:1500] if r.request.post_data else "", flush=True)
        if t in ("xhr", "fetch"):
            try: print("   BODY:", r.text()[:500].replace("\n", " "), flush=True)
            except Exception as e: print("   nobody", e)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width":1500,"height":1400})
    links = set()
    for u in ["https://climatetoolbox.org/", "https://climatetoolbox.org/tool/seasonal-forecast-graphs",
              "https://climatetoolbox.org/tool/Seasonal-Forecast-Graphs/", "https://climatetoolbox.org/data/seasonal-climate-data",
              "https://climatetoolbox.org/tool/Climate-Mapper"]:
        print("=====", u, flush=True)
        try:
            pg.goto(u, timeout=60000); pg.wait_for_timeout(4000)
            ls = {a for a in pg.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)")}
            links |= ls; print("TEXT", pg.inner_text("body")[:1200].replace("\n"," | "))
        except Exception as e: print("ERR", e)
    print("LINKS"); [print("  ", l) for l in sorted(links)]
    pg.on("response", on_resp)
    for l in [l for l in sorted(links) if re.search("season", l, re.I) and re.search("tool|graph", l, re.I)][:4]:
        print("##### OPEN", l, flush=True)
        try:
            pg.goto(l, timeout=60000); pg.wait_for_timeout(20000); print("TEXT", pg.inner_text("body")[:2500].replace("\n"," | "))
        except Exception as e: print("ERR", e)
