"""Long Lead Outlooks: download the latest 7-month forecasts and draw the images.

Usage: python long-lead/build.py <group|All> <outdir>

Data: the downscaled NMME monthly forecasts behind the Climate Toolbox
"Seasonal Forecast Graphs", read straight from its data server. Towns use the
nearest grid cell; places with an "area" in locations.json use the average of
the cells inside the box, or inside the county outline in counties.json.
If anything is missing the build stops, so the published images stay as they are.
"""
import json, os, re, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import netCDF4
import numpy as np
from matplotlib.path import Path
from render import render

HERE = os.path.dirname(os.path.abspath(__file__))
URL = ("http://thredds.northwestknowledge.net:8080/thredds/dodsC/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/"
       "bcsd-nmme/monthlyForecasts/bcsd_nmme_metdata_%s_forecast_1monthAverage.nc")
MODELS = ["NCAR", "NCAR_CESM1", "GEM5.2_NEMO", "CanESM5", "CFSv2"]


def load(name):
    return json.load(open(os.path.join(HERE, name), encoding="utf8"))


def month_labels(ds):
    """Month names and the date label, after checking all models cover the same months."""
    times = [tuple(float(x) for x in d["time"][:]) for d in ds]
    if len(set(times)) != 1:
        sys.exit("The models cover different months; the server may be mid-update. Try again later.")
    days = [date(1900, 1, 1) + timedelta(days=t) for t in times[0]]
    n = [d.year * 12 + d.month for d in days]
    if n != list(range(n[0], n[0] + 7)):
        sys.exit(f"Expected 7 months in a row, got {days}")
    a, b = days[0], days[-1]
    first = f"{a:%b}" if a.year == b.year else f"{a:%b %Y}"
    return days, [f"{d:%b}" for d in days], f"{first} – {b:%b %Y}"


def cells(loc, la, lo, counties):
    """Slice of the grid for a location, and which cells in it to average."""
    if "area" not in loc:
        i, j = int(abs(la - loc["lat"]).argmin()), int(abs(lo - loc["lon"]).argmin())
        return np.s_[i:i + 1, j:j + 1, :], np.ones((1, 1), bool)
    box = re.search(r"\(([\d.]+)–([\d.]+)°N, ([\d.]+)–([\d.]+)°W", loc["area"])
    if box:
        s, n, e, w = map(float, box.groups())
        w, e, outline = -w, -e, None
    else:
        outline = Path(counties[loc["name"]]["coordinates"][0])
        (w, s), (e, n) = outline.vertices.min(0), outline.vertices.max(0)
    i, j = np.where((la >= s) & (la <= n))[0], np.where((lo >= w) & (lo <= e))[0]
    x, y = np.meshgrid(lo[j], la[i])
    mask = np.ones(x.shape, bool) if outline is None else \
        outline.contains_points(np.c_[x.ravel(), y.ravel()]).reshape(x.shape)
    return np.s_[i[0]:i[-1] + 1, j[0]:j[-1] + 1, :], mask


def fetch(locations):
    ds = [netCDF4.Dataset(URL % m) for m in MODELS]
    la, lo = np.array(ds[0]["lat"][:]), np.array(ds[0]["lon"][:])
    days, months, label = month_labels(ds)
    counties = load("counties.json")
    towns = []
    for loc in locations:
        sl, mask = cells(loc, la, lo, counties)
        t = dict(loc)
        for key, var in (("temp", "tmp2m_anom"), ("pcp", "prate_anom")):
            v = np.array([np.nanmean(np.ma.filled(d[var][sl].astype(float), np.nan)[mask], axis=0) for d in ds])
            if v.shape != (5, 7) or not np.isfinite(v).all():
                sys.exit(f"Missing {var} data for {loc['name']}")
            t[key + "_mean"], t[key + "_low"], t[key + "_high"] = (f(0).tolist() for f in (v.mean, v.min, v.max))
        towns.append(t)
    now = datetime.now(ZoneInfo("America/Chicago"))
    return {"months": months, "year_label": label, "issued": f"Retrieved {now:%b} {now.day}, {now.year}",
            "towns": towns}, days[0]


if __name__ == "__main__":
    want, out = sys.argv[1], sys.argv[2]
    groups = [g for g in load("locations.json")["groups"] if want.lower() in ("all", g["label"].lower())]
    if not groups:
        sys.exit(f"Unknown group: {want}")
    data, first = fetch([l for g in groups for l in g["locations"]])
    today = datetime.now(ZoneInfo("America/Chicago")).date()
    if (first.year * 12 + first.month) < (today.year * 12 + today.month):
        sys.exit(f"The server's forecast starts {first:%b %Y}, which is already past. Not publishing old data.")
    os.makedirs(out, exist_ok=True)
    for t in data["towns"]:
        render(data, t, os.path.join(out, t["file"]))
    print(f"{len(data['towns'])} images, {data['year_label']}, {data['issued']}")
    if os.environ.get("SAVE_DATA"):
        json.dump(data, open(os.environ["SAVE_DATA"], "w"))
