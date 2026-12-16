"""Temporary: is the Climate Toolbox data server up?"""
import urllib.request
for u in ["http://thredds.northwestknowledge.net:8080/thredds/catalog.html",
          "https://thredds.northwestknowledge.net/thredds/catalog.html",
          "http://thredds.northwestknowledge.net:8080/thredds/reacch_climate_NMME_catalog.html",
          "http://thredds.northwestknowledge.net:8080/thredds/catalog/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/bcsd-nmme/catalog.html"]:
    try:
        r = urllib.request.urlopen(u, timeout=30); print(r.status, u, r.read()[:6000].decode("utf8", "replace"))
    except Exception as e: print("ERR", u, e)
