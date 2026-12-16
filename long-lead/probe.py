"""Temporary: find the data requests behind the Climate Toolbox graphs."""
import os
from playwright.sync_api import sync_playwright
os.makedirs("probe", exist_ok=True)
seen = []
def on_resp(r):
    u = r.url
    if r.request.resource_type in ("xhr", "fetch", "document", "script"):
        line = f"{r.status} {r.request.resource_type} {r.request.method} {u}"
        if r.request.post_data: line += " POST:" + r.request.post_data[:1500]
        print(line[:3000], flush=True)
        if r.request.resource_type in ("xhr", "fetch"):
            try: print("   BODY:", r.text()[:600].replace("\n", " "), flush=True)
            except Exception as e: print("   nobody", e)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width":1500,"height":1400})
    pg.on("response", on_resp)
    pg.goto("https://climatetoolbox.org/tool/Seasonal-Forecast-Graphs", timeout=90000)
    pg.wait_for_timeout(25000)
    pg.screenshot(path="probe/page.png", full_page=True)
    open("probe/page.html","w").write(pg.content())
    print("FRAMES", [f.url for f in pg.frames])
    print("TEXT", pg.inner_text("body")[:5000])
