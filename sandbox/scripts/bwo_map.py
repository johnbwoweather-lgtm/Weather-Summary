#!/usr/bin/env python3
"""Blue Water Outlook map maker.

  python bwo_map.py list
  python bwo_map.py qpf7 -o rain.png [--region KS] [--site "Plant A,38.9,-97.6"] [--note "Short key point"]
  python bwo_map.py custom --spec spec.json -o map.png
  python bwo_map.py all -o outdir        (every catalogue map, plus status.json)

Each map stops with an error, and draws nothing, if its data is missing or out of date.
"""
import argparse, json, os, re, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
from basemap import Map, INK
from shapely.geometry import shape

CT = ZoneInfo("America/Chicago")
MS = "https://mapservices.weather.noaa.gov"
V, EV = MS + "/vector/rest/services", MS + "/eventdriven/rest/services"
NDFD = "https://tgftp.nws.noaa.gov/SL.us008001/ST.opnl/DF.gr2/DC.ndfd/AR.conus/VP.001-003/"
USDM = "https://droughtmonitor.unl.edu/data/json/"
BBOX = "&geometry=-126,23.5,-66,50&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects"
FIX = os.environ.get("BWO_FIXTURES")     # folder of made-up data for tests; maps are stamped SAMPLE


class NoData(Exception):
    pass


OLD = {}
if os.environ.get("BWO_OLD") and os.path.exists(os.path.join(os.environ["BWO_OLD"], "status.json")):
    OLD = {**json.load(open(os.path.join(os.environ["BWO_OLD"], "status.json"))), "dir": os.environ["BWO_OLD"]}


class Skip(Exception):
    """This slot has nothing to show right now; leave it off the page."""


_cache = {}


def get(url, key=None, span=None, tries=3, wait=120):
    keep = url.startswith(NDFD[:60]) or "noaa-gfs" in url or "/precip/stageIV/" in url or "watch_warn_adv" in url      # shared by several maps
    if keep and (url, span) in _cache:
        return _cache[url, span]
    if FIX:
        p = os.path.join(FIX, key)
        if not os.path.exists(p):
            raise NoData(f"no test file {key}")
        return open(p, "rb").read()
    err = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "BlueWaterOutlook-maps (john.bwoweather@gmail.com)", **({"Range": f"bytes={span}"} if span else {})})
            with urllib.request.urlopen(req, timeout=wait) as r:
                d = r.read()
            if url.endswith(".bin") and b"7777" not in d[-200:] and n < tries - 1:      # cut short: NOAA is replacing the file, so wait and ask again
                print("SHORT FILE, trying again:", url.rsplit("/", 1)[-1], len(d), flush=True); time.sleep(20 * (n + 1)); continue
            if keep and len(d) > 400:
                _cache[url, span] = d
            return d
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            err = e
        if n < tries - 1:
            time.sleep(6 * (n + 1))
    raise NoData(f"{urllib.parse.urlparse(url).netloc} did not answer: {err}")


def layer(service, lid, key):
    """All features of one NOAA map layer, with lower-case field names."""
    feats, off = [], 0
    while True:
        u = f"{service}/{lid}/query?where=1%3D1&outFields=*{BBOX}&outSR=4326&f=geojson&maxAllowableOffset=0.01&orderByFields=objectid&resultOffset={off}&resultRecordCount=1000"
        for n in range(3):                       # NOAA's map service sometimes answers with an error for a moment
            j = json.loads(get(u, key + ".json"))
            if "error" not in j or FIX:
                break
            time.sleep(8 * (n + 1))
        if "error" in j:
            raise NoData(f"{key}: NOAA map service error {j['error']}")
        new = j.get("features", [])
        for f in new:
            f["properties"] = {k.lower(): v for k, v in (f.get("properties") or {}).items()}
        feats += [f for f in new if f.get("geometry")]
        more = j.get("exceededTransferLimit") or (j.get("properties") or {}).get("exceededTransferLimit")
        if FIX or not new or not more:
            return feats
        off += len(new)


def when(v):
    """NOAA gives times as epoch milliseconds or text in several forms."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000, timezone.utc)
    s = str(v).strip().rstrip("Z")
    for f in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y", "%Y%m%d%H", "%Y%m%d", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M:%S %p"):
        try:
            return datetime.strptime(s, f).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    try:                                          # any other written date, e.g. "12Z Dec 18 2026"
        from dateutil import parser
        t = parser.parse(re.sub(r"(\d{2})(\d{2})?Z", lambda m: f"{m[1]}:{m[2] or '00'}", str(v)))
        return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t
    except Exception:
        return None


def fresh(feats, max_hours, what):
    """Newest file time in the layer; stops if there is none or it is too old."""
    if not feats:
        raise NoData(f"{what}: the service returned nothing")
    t = [when(f["properties"].get("idp_filedate")) for f in feats]
    t = max([x for x in t if x], default=None)
    if not t:
        raise NoData(f"{what}: no file time, so its age can't be confirmed")
    age = (datetime.now(timezone.utc) - t).total_seconds() / 3600
    if age > max_hours:
        raise NoData(f"{what}: data is {age:.0f} hours old (limit {max_hours})")
    return t


def stamp(t):
    return t.astimezone(CT).strftime("%b %-d, %Y, %-I:%M %p CT")


def day(t, f="%b %-d"):
    return t.strftime(f)


def span(feats, a="start_date", b="end_date"):
    p = feats[0]["properties"]; s, e = when(p.get(a)), when(p.get(b))
    return f"Valid {day(s)} – {day(e, '%b %-d, %Y')}" if s and e else None


# ------------------------------------------------------------------ climate outlooks
WARM = {33: "#f9dcc0", 40: "#f3b98a", 50: "#e88a55", 60: "#d55a30", 70: "#b23318", 80: "#8a1f0f", 90: "#611208"}
COOL = {33: "#d5e4f2", 40: "#aacbe6", 50: "#74a9d6", 60: "#4183be", 70: "#1f5f9e", 80: "#12437a", 90: "#0a2c55"}
WET = {33: "#d5ebd3", 40: "#a9d7a8", 50: "#73bd7c", 60: "#3f9c57", 70: "#1f7a40", 80: "#0f5a2d", 90: "#073c1d"}
DRY = {33: "#f1e2c2", 40: "#e0c48d", 50: "#c99f58", 60: "#a97a32", 70: "#845a1e", 80: "#613f12", 90: "#402808"}


def season(s):
    """'JFM 2027' -> 'January – March 2027'"""
    m = re.fullmatch(r"([A-Z]{3}) (\d{4})", str(s).strip()); i = "JFMAMJJASONDJF".find(m.group(1)) if m else -1
    n = "January February March April May June July August September October November December".split()
    return f"{n[i % 12]} – {n[(i + 2) % 12]} {m.group(2)}" if i >= 0 else s


def strong_areas(m, fs, temp, winter_half):
    """Name each sizable area with odds of 50% or more: Cold/Mild or Dry/Wet (Cool/Warm from April to October).
    If one side never reaches 50%, a very large 40% area is named instead."""
    from shapely.ops import polylabel, unary_union
    from basemap import project
    words = {("a", 1): ("Mild" if winter_half else "Warm", "#a3220f"), ("b", 1): ("Cold" if winter_half else "Cool", "#0f4c97"), ("a", 0): ("Wet", "#0f6b33"), ("b", 0): ("Dry", "#7a4b12")}
    for side in "ab":
        by = {}; top = max([float(f["properties"].get("prob") or 0) for f in fs if str(f["properties"].get("cat", "")).lower().startswith("above" if side == "a" else "below") and project(shape(f["geometry"])).buffer(0).intersects(m.land)], default=0)
        least = 50 if top >= 49.5 else 40; small = 1.2e11 if least == 50 else 4e11
        for f in fs:
            pr = float(f["properties"].get("prob") or 0)
            if str(f["properties"].get("cat", "")).lower().startswith("above" if side == "a" else "below") and pr >= least - .5:
                g = project(shape(f["geometry"])).buffer(0).intersection(m.land)
                if not g.is_empty: by.setdefault(pr, []).append(g)
        if not by:
            continue
        levels = sorted(by); area = unary_union([g.buffer(2000) for v in by.values() for g in v])
        for part in getattr(area, "geoms", [area]):
            if part.area < (small if not m.region else .06 * m.land.area):
                continue
            # center the word on the strongest level that is big enough to hold it
            for lv in levels[::-1]:
                core = unary_union([g for k in levels if k >= lv for g in by[k]]).intersection(part); polys = [q for q in getattr(core, "geoms", [core]) if q.geom_type == "Polygon"]
                big = max(polys, key=lambda q: q.area, default=None)
                if big is not None and (big.area > 1e11 or lv == levels[0]):
                    break
            c = polylabel(big, 20000); word, col = words[(side, int(bool(temp)))]
            m.ax.text(c.x, c.y, word, fontsize=27, weight="bold", color=col, ha="center", va="center", path_effects=m._halo(5), zorder=14)


def week34(kind):
    """CPC week 3-4 outlook, published as a shapefile every Friday."""
    import io, zipfile, shapefile
    z = zipfile.ZipFile(io.BytesIO(get(f"https://ftp.cpc.ncep.noaa.gov/GIS/us_tempprcpfcst/wk34{kind}_latest.zip", f"wk34{kind}.zip"))); n = f"wk34{kind}_latest."
    rd = shapefile.Reader(**{k: io.BytesIO(z.read(n + k)) for k in ("shp", "dbf", "shx")}); out = []
    for x in rd.iterShapeRecords():
        p = {k.lower(): v for k, v in x.record.as_dict().items()}; d = p["fcst_date"]
        for k in ("fcst_date", "start_date", "end_date"):
            p[k] = p[k].strftime("%Y-%m-%d")
        p["idp_filedate"] = int(datetime(d.year, d.month, d.day, 20, tzinfo=timezone.utc).timestamp() * 1000)
        if x.shape.points:
            out.append({"properties": p, "geometry": x.shape.__geo_interface__})
    return out


def cpc(svc, lid, temp, title, hours, key):
    def run(o):
        fs = week34(lid) if svc == "week34" else layer(f"{V}/outlooks/{svc}/MapServer", lid, key); t = fresh(fs, hours, title)
        p = fs[0]["properties"]
        sub = span(fs) or (f"Valid {season(p['valid_seas'])}" if p.get("valid_seas") else "See issue time below")
        m = Map(title, sub + "  ·  Chance of conditions above or below normal", o.region, bool(FIX))
        hi, lo = (WARM, COOL) if temp else (WET, DRY)
        seen = set()
        for f in sorted(fs, key=lambda f: float(f["properties"].get("prob") or 0)):
            c, pr = str(f["properties"].get("cat", "")).lower(), float(f["properties"].get("prob") or 0)
            lev = max([k for k in hi if k <= pr + .5], default=33)
            col = hi[lev] if c.startswith("above") else lo[lev] if c.startswith("below") else "#c9ced4" if c.startswith("normal") else None
            if col:
                m.fill(f["geometry"], col); seen.add((c[:5], lev))
        if not seen:
            raise NoData(f"{title}: no known categories in the data")
        if re.search(r"\d+–\d+ Day|Week 3", title):
            t0 = when(p.get("start_date")) or datetime.now(timezone.utc); strong_areas(m, fs, temp, t0.month in (11, 12, 1, 2, 3))
        names = ("Warmer", "Cooler") if temp else ("Wetter", "Drier")
        items = []
        for nm, ramp, c in ((names[0], hi, "above"), (names[1], lo, "below")):
            items.append((nm + " than normal", None, "group"))
            items += [(f"{k}–{n}%", ramp[k]) for k, n in ((33, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90)) if k <= max([50] + [s[1] for s in seen])]
        items += [("Near normal", "#c9ced4"), ("Equal chances", "#f1f4f7")]
        m.legend("Probability", items, o.note)
        m.sites(o.site); m.save(o.out, "NOAA Climate Prediction Center", stamp(t))
    return run


# ------------------------------------------------------------------ rain forecast
QPF = [(.01, "#e3f3df"), (.1, "#bfe3bb"), (.25, "#8fcb92"), (.5, "#57ab69"), (.75, "#2d8a63"), (1, "#3fa7c9"), (1.5, "#2a7fb8"), (2, "#1f589c"),
       (3, "#4b3a94"), (4, "#7d3c98"), (5, "#b03a7c"), (7, "#d1495b"), (10, "#f2a541"), (15, "#fbe08a")]


QPF_STEPS = [.01, .1, .25, .5, .75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 7, 10, 15, 20]


def rain_cities(m, fs, least):
    """Name cities in the heavier areas with the forecast range they fall in, wettest first."""
    from basemap import CITIES, T
    from shapely.geometry import Point
    from shapely.prepared import prep
    shapes = [(float(f["properties"].get("qpf") or 0), shape(f["geometry"])) for f in fs]
    shapes = [(v, prep(g if g.is_valid else g.buffer(0))) for v, g in shapes if v >= least]; rows = []
    for c, la, lo in CITIES:
        x, y = T.transform(lo, la); v = max([v for v, g in shapes if g.contains(Point(lo, la))], default=0)
        if v >= least and m.land.buffer(10000).contains(Point(x, y)):
            rows.append((v, c, la, lo, x, y))
    done, w = [], m.ext[2] - m.ext[0]
    for v, c, la, lo, x, y in sorted(rows, reverse=True)[:22]:
        hi = next((k for k in QPF_STEPS if k > v + 1e-6), None); lab = f"{c} {v:g}–{hi:g}" if hi else f"{c} {v:g}+"
        half = len(lab) * w * .0040                       # about half the label's width on the map
        if any(abs(x - a) < half + h + w * .004 and abs(y - b) < w * .024 for a, b, h in done):
            continue
        done.append((x, y, half)); m.point(lo, la, INK, 4.5, z=12); m.text(lo, la, lab, fontsize=11, va="bottom")


def qpf(lid, title, key, least):
    def run(o):
        fs = layer(f"{V}/precip/wpc_qpf/MapServer", lid, key); t = fresh(fs, 30, title)
        p = fs[0]["properties"]; s, e = when(p.get("start_time")), when(p.get("end_time"))
        sub = f"{stamp(s)} to {stamp(e)}" if s and e else f"Forecast period: {p.get('valid_time') or 'see issue time below'}"
        m = Map(title, sub, o.region, bool(FIX)); top = 0
        for f in sorted(fs, key=lambda f: float(f["properties"].get("qpf") or 0)):
            v = float(f["properties"].get("qpf") or 0)
            if v < .01:
                continue
            top = max(top, v); m.fill(f["geometry"], [c for k, c in QPF if k <= v + 1e-6][-1], lw=.2)
        if not m.region:
            rain_cities(m, fs, least)
        lab = [k for k, _ in QPF]
        items = [(f"{k:g} – {lab[i + 1]:g}" if i + 1 < len(lab) else f"{k:g}+", c) for i, (k, c) in enumerate(QPF) if k <= max(top, 2)]
        m.legend("Rain and melted snow\n(inches)", items[::-1], o.note)
        m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center", stamp(t))
    return run


# ------------------------------------------------------------------ NWS gridded forecast (temperature, snow, gusts)
def grid_lonlat(ec, g, nx, ny, k):
    """Longitude and latitude of each grid point, worked out from the file's own map projection."""
    from pyproj import Proj
    F = lambda n: ec.codes_get(g, n, float)
    sy = 1 if ec.codes_get(g, "jScansPositively", int) else -1
    if ec.codes_get(g, "gridType") == "lambert":
        wrap = lambda x: x - 360 if x > 180 else x
        p = Proj(proj="lcc", lat_1=F("Latin1InDegrees"), lat_2=F("Latin2InDegrees"), lat_0=F("LaDInDegrees"), lon_0=wrap(F("LoVInDegrees")), R=F("radius") if F("radius") > 6e6 else 6371200)
        x0, y0 = p(wrap(F("longitudeOfFirstGridPointInDegrees")), F("latitudeOfFirstGridPointInDegrees"))
        x, y = np.meshgrid(x0 + np.arange(0, nx, k) * F("DxInMetres"), y0 + sy * np.arange(0, ny, k) * F("DyInMetres"))
        return p(x, y, inverse=True)
    if ec.codes_get(g, "gridType") == "regular_ll":
        x = F("longitudeOfFirstGridPointInDegrees") + np.arange(0, nx, k) * F("iDirectionIncrementInDegrees")
        return np.meshgrid(np.where(x > 180, x - 360, x), F("latitudeOfFirstGridPointInDegrees") + sy * np.arange(0, ny, k) * F("jDirectionIncrementInDegrees"))
    raise NoData(f"unexpected grid type {ec.codes_get(g, 'gridType')}")


def grids(name):
    ll, out = read_grib(get(NDFD + name, name))
    age = (datetime.now(timezone.utc) - max(r for r, _, _ in out)).total_seconds() / 3600
    if age > 18:
        raise NoData(f"{name}: forecast is {age:.0f} hours old")
    return ll, sorted(out, key=lambda r: r[1])


def read_grib(raw, most=700):
    import eccodes as ec
    with tempfile.NamedTemporaryFile(delete=False) as tf:
        tf.write(raw)
    out, ll = [], None
    with open(tf.name, "rb") as fh:
        while (g := ec.codes_grib_new_from_file(fh)) is not None:
            I = lambda k: ec.codes_get(g, k, int)
            nx, ny = I("Nx"), I("Ny"); k = max(1, nx // most)
            v = ec.codes_get_array(g, "values").reshape(ny, nx).astype(float)
            # NWS writes every second row right-to-left; put them all left-to-right
            if I("alternativeRowScanning"):
                v[1::2] = v[1::2, ::-1].copy()
            v[v == ec.codes_get(g, "missingValue")] = np.nan
            if ll is None:
                ll = grid_lonlat(ec, g, nx, ny, k)
            run = datetime.strptime(f"{I('dataDate')}{I('dataTime'):04d}", "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
            if I("productDefinitionTemplateNumber") == 8:          # a period: use its stated end
                end = datetime(*[I(n + "OfEndOfOverallTimeInterval") for n in ("year", "month", "day", "hour", "minute")], tzinfo=timezone.utc)
            else:                                                  # a single time: start plus lead
                end = run + I("forecastTime") * {0: timedelta(minutes=1), 1: timedelta(hours=1)}[I("indicatorOfUnitOfTimeRange")]
            out.append((run, end, v[::k, ::k])); ec.codes_release(g)
    os.unlink(tf.name)
    if not out:
        raise NoData("the grid file was empty")
    return ll, out


def city_values(m, lon, lat, v, fmt="{:.0f}", least=None, names=False, outside=False):
    """Print the value at cities, skipping any that would crowd or fall below 'least'."""
    from basemap import CITIES, T
    done, w, out = [], m.ext[2] - m.ext[0], []
    for c, la, lo in CITIES:
        x, y = T.transform(lo, la)
        if any(abs(x - a) < w * (.085 if names else .05) and abs(y - b) < w * .04 for a, b in done) or not m.land.buffer(10000).contains(shape({"type": "Point", "coordinates": (x, y)})):
            continue
        i = np.unravel_index(np.nanargmin((lat - la) ** 2 + ((lon - lo) * np.cos(np.radians(la))) ** 2), lat.shape)
        if np.isfinite(v[i]) and abs(lat[i] - la) < .15 and abs(lon[i] - lo) < .25 and (least is None or v[i] >= least):
            done.append((x, y))
            if outside and not m.region:
                out.append((v[i], f"{c} {fmt.format(v[i])}", lo, la)); continue
            if names and not m.region:
                m.point(lo, la, INK, 4, z=12); m.text(lo, la, f"{c} {fmt.format(v[i])}", fontsize=11, va="bottom")
                continue
            m.text(lo, la, "0" if (fmt == "{:+.0f}" and abs(v[i]) < .5) or (fmt == "{:+.1f}" and abs(v[i]) < .05) else fmt.format(v[i]), fontsize=13, va="top" if m.region else "center")
    if out:
        m.callouts([k[1:] for k in sorted(out, reverse=True)], lon, lat, np.nan_to_num(v) >= least)


TEMP_C = ["#3b1a6e", "#5a3a9c", "#6f6bc4", "#4c7fc9", "#5aa3dc", "#8cc7ea", "#bfe2f3", "#d6ecd9", "#b5dba0", "#f7ea9c", "#f9cf6b", "#f3a64a", "#e57436", "#cc4427", "#9c1f1c", "#66101a"]


def temp_days():
    """NWS highs and lows (deg F) for up to 7 days: [(date, high, low), ...] and the grid, newest forecast first."""
    got = {}
    for name, off in (("ds.maxt.bin", 8), ("ds.mint.bin", 0)):           # a high belongs to the day before its 00Z end
        got[name] = {}
        for part in ("VP.004-007/", "VP.001-003/"):
            ll, out = read_grib(get(NDFD.replace("VP.001-003/", part) + name, f"{part[3:10]}_{name}"))
            if datetime.now(timezone.utc) - out[0][0] > timedelta(hours=18):
                raise NoData(f"{name}: forecast is from {stamp(out[0][0])}")
            for run_t, end, k in out:
                got[name][(end - timedelta(hours=off)).astimezone(CT).date()] = (k * 9 / 5 - 459.67, run_t)
    hi, lo = got["ds.maxt.bin"], got["ds.mint.bin"]
    days = [d for d in sorted(set(hi) & set(lo)) if d >= datetime.now(CT).date()][:7]
    for d in days:
        for v, _ in (hi[d], lo[d]):
            if not -90 < np.nanmin(v) <= np.nanmax(v) < 145:
                raise NoData(f"Temperatures for {d}: values out of range ({np.nanmin(v):.0f} to {np.nanmax(v):.0f})")
    return ll, [(d, hi[d], lo[d]) for d in days]


def normals(d, lon, lat):
    """1991-2020 normal high and low (deg F) for a date, from NOAA nClimGrid monthly means, on our grid."""
    from basemap import HERE
    from scipy.ndimage import map_coordinates
    z = np.load(os.path.join(HERE, "data", "normals.npz")); out = []
    # straight line between the middles of the two nearest months
    prev = (d.replace(day=1) - timedelta(days=1)) if d.day < 15 else d
    m0 = prev.month - 1; nxt = (prev.replace(day=1) + timedelta(days=32)).replace(day=15); w = (d - prev.replace(day=15)).days / (nxt - prev.replace(day=15)).days
    for k in ("tmax", "tmin"):
        a = z[k].astype(float) / 100; a[z[k] == -32768] = np.nan; g = (1 - w) * a[m0] + w * a[(m0 + 1) % 12]
        out.append(map_coordinates(g, [(lat - z["lat0"]) / z["dlat"], (lon - z["lon0"]) / z["dlon"]], order=1, cval=np.nan))
    return out


DEP_L = [-60, -30, -20, -15, -10, -5, 5, 10, 15, 20, 30, 60]
DEP_C = ["#2a1a5e", "#173f7a", "#2f6cab", "#5f9bcd", "#a3c8e6", "#eef0f2", "#f9d3b0", "#f0a36b", "#dd6b3a", "#b93a1f", "#7a1611"]

DEP_LAB = ["More than 30 below", "20 to 30 below", "15 to 20 below", "10 to 15 below", "5 to 10 below", "Within 5 of normal", "5 to 10 above", "10 to 15 above", "15 to 20 above", "20 to 30 above", "More than 30 above"]


def temps(kind, n):
    def run(o):
        (lon, lat), days = temp_days()
        if n > len(days):
            raise Skip
        d, (hi, run_t), (lo, _) = days[n - 1]; date = f"{d:%A, %B %-d}"
        what = {"high": "High Temperature", "low": "Low Temperature", "dep": "Temperature Departure"}[kind]
        o.title = f"{date}: {what.lower().capitalize()}"
        if kind == "dep":
            from scipy.ndimage import gaussian_filter
            nh, nl = normals(d, lon, lat); v = (hi + lo) / 2 - (nh + nl) / 2
            ok = np.isfinite(v); w = gaussian_filter(ok.astype(float), 1.2); v = np.where(ok, gaussian_filter(np.where(ok, v, 0), 1.2) / np.maximum(w, 1e-6), np.nan)
            if abs(np.nanmean(v)) > 25 or np.nanmax(np.abs(v)) > 70:
                raise NoData(f"Departure for {d}: values look wrong (average {np.nanmean(v):.0f})")
            m = Map(f"{date}: {what}", "Average of the high and low, compared with the 1991–2020 normal", o.region, bool(FIX))
            m.contour(lon, lat, np.clip(v, -59.9, 59.9), DEP_L, DEP_C); city_values(m, lon, lat, v, "{:+.0f}")
            m.legend("Departure (°F)", list(zip(DEP_LAB, DEP_C))[::-1], o.note); src = "National Weather Service forecast (NDFD); normals from NOAA nClimGrid, 1991–2020"
        else:
            v = hi if kind == "high" else lo; lv = list(range(-40, 121, 10))
            m = Map(f"{date}: {what}", "Forecast daytime high" if kind == "high" else "Forecast morning low", o.region, bool(FIX))
            m.contour(lon, lat, np.clip(v, -39.9, 119.9), lv, TEMP_C); city_values(m, lon, lat, v)
            m.legend("Temperature (°F)", [(f"{a} to {a + 10}", c) for a, c in zip(lv, TEMP_C) if a + 10 > np.nanmin(v) and a < np.nanmax(v)][::-1], o.note)
            src = "National Weather Service gridded forecast (NDFD)"
        m.sites(o.site); m.save(o.out, src, stamp(run_t))
    return run


# ------------------------------------------------------------------ station maps: current conditions and the past 7 days
def surface(m, pts, smooth):
    """Fill the space between stations: [(lon, lat, value)] -> map grid X, Y, values."""
    from basemap import T
    from scipy.interpolate import griddata
    from scipy.ndimage import gaussian_filter
    a = np.array(pts); x, y = T.transform(a[:, 0], a[:, 1]); x0, y0, x1, y1 = m.ext
    X, Y = np.meshgrid(np.linspace(x0, x1, 420), np.linspace(y0, y1, 250)); q = np.column_stack([x, y])
    z = griddata(q, a[:, 2], (X, Y), "linear"); z = np.where(np.isfinite(z), z, griddata(q, a[:, 2], (X, Y), "nearest"))
    return X, Y, gaussian_filter(z, smooth)


def drop_bad(pts, limit):
    """Remove stations far from the middle value of their 10 nearest neighbors (broken sensors)."""
    from basemap import T
    from scipy.spatial import cKDTree
    a = np.array(pts); q = np.column_stack(T.transform(a[:, 0], a[:, 1])); _, i = cKDTree(q).query(q, k=11)
    return [tuple(p) for p, n in zip(a, i) if abs(p[2] - np.median(a[n[1:], 2])) <= limit]


def station_values(m, pts, fmt):
    """Print station values, evenly thinned."""
    from basemap import T
    from shapely.geometry import Point
    done, w = [], m.ext[2] - m.ext[0]; land = m.land.buffer(8000)
    x0, y0, x1, y1 = m.ext; xy = [(*T.transform(p[0], p[1]), p) for p in pts]
    for gy in np.arange(y0, y1, w * .048):                          # one station nearest each point of an even grid
        for gx in np.arange(x0, x1, w * .056):
            c = min(xy, key=lambda t: (t[0] - gx) ** 2 + (t[1] - gy) ** 2)
            if np.hypot(c[0] - gx, c[1] - gy) < w * .03 and land.contains(Point(c[0], c[1])) and not any(abs(c[0] - a) < w * .04 and abs(c[1] - b) < w * .032 for a, b in done):
                done.append((c[0], c[1])); v = fmt.format(c[2][2]); m.ax.text(c[0], c[1], "0" if v in ("-0", "+0") else v, fontsize=12, weight="bold", color=INK, ha="center", va="center", path_effects=m._halo(3), zorder=12)


def metars():
    """Latest airport observations (NWS Aviation Weather Center), lower 48, from the past 90 minutes."""
    import csv, gzip, io
    txt = ""
    for n in range(3):                           # the file is replaced every minute and is sometimes incomplete
        try:
            txt = gzip.decompress(get("https://aviationweather.gov/data/cache/metars.cache.csv.gz", "metars.csv.gz")).decode("utf8", "replace")
        except (OSError, EOFError):
            txt = ""
        if "raw_text," in txt or FIX:
            break
        time.sleep(15 * (n + 1))
    if "raw_text," not in txt:
        raise NoData("Airport observations: the file was incomplete")
    txt = txt[txt.index("raw_text,"):]
    out, now = [], datetime.now(timezone.utc); num = lambda v: float(v) if v not in (None, "") else None
    for row in csv.DictReader(io.StringIO(txt)):
        try:
            la, lo, t = float(row["latitude"]), float(row["longitude"]), datetime.fromisoformat(row["observation_time"].replace("Z", "+00:00"))
        except (ValueError, KeyError, TypeError):
            continue
        if 24 < la < 50 and -126 < lo < -66 and now - t < timedelta(minutes=90):
            c, d, w = num(row["temp_c"]), num(row["dewpoint_c"]), num(row["wind_speed_kt"])
            out.append(dict(lon=lo, lat=la, t=t, temp=None if c is None else c * 1.8 + 32, dew=None if d is None else d * 1.8 + 32, wind=None if w is None else w * 1.15078, slp=num(row["sea_level_pressure_mb"])))
    if len(out) < 600:
        raise NoData(f"Airport observations: only {len(out)} current stations")
    return out


def feels(T_, dew, wind):
    """NWS wind chill (50 F and below with wind) or heat index (80 F and above); otherwise the air temperature."""
    if T_ is None or wind is None or dew is None:
        return None
    if T_ <= 50 and wind > 3:
        return 35.74 + .6215 * T_ - 35.75 * wind ** .16 + .4275 * T_ * wind ** .16
    if T_ >= 80:
        c, d = (T_ - 32) / 1.8, (dew - 32) / 1.8; R = 100 * np.exp(17.625 * d / (243.04 + d)) / np.exp(17.625 * c / (243.04 + c))
        if R >= 40:
            return -42.379 + 2.04901523 * T_ + 10.14333127 * R - .22475541 * T_ * R - .00683783 * T_ ** 2 - .05481717 * R ** 2 + .00122874 * T_ ** 2 * R + .00085282 * T_ * R ** 2 - .00000199 * T_ ** 2 * R ** 2
    return T_


DEW_C = ["#6b4a1f", "#8f6a35", "#b48d57", "#d3b88a", "#ead9b8", "#f1ecd9", "#d8ebd0", "#aed7a8", "#79bd86", "#43996a", "#1f7a6b", "#0f5568"]


def now_map(kind):
    def run(o):
        ob = metars(); t = max(x["t"] for x in ob); t = min(t, datetime.now(timezone.utc))
        title = {"temp": "Current Temperature", "dew": "Current Dew Point", "feels": "Current Feels-Like Temperature", "slp": "Current Sea-Level Pressure"}[kind]
        val = (lambda x: feels(x["temp"], x["dew"], x["wind"])) if kind == "feels" else lambda x: x[kind]
        pts = [(x["lon"], x["lat"], val(x)) for x in ob if val(x) is not None]
        pts = drop_bad(pts, 8 if kind == "slp" else 22)
        if len(pts) < 250:
            raise NoData(f"{title}: only {len(pts)} stations")
        m = Map(title, f"Observed near {stamp(t)}", o.region, bool(FIX)); X, Y, Z = surface(m, pts, 5 if kind == "slp" else 1.6)
        if kind == "slp":
            lv = list(range(960, 1064, 4)); cmap = matplotlib_ramp(["#5b3a94", "#4183be", "#b9d8ea", "#f4f5f6", "#fbe0b8", "#ee9f57", "#b9471f"], len(lv) - 1)
            cf = m.ax.contourf(X, Y, np.clip(Z, 960.1, 1059.9), levels=lv, colors=cmap, zorder=3, alpha=.85); cf.set_clip_path(m.clip)
            cl = m.ax.contour(X, Y, Z, levels=lv, colors=INK, linewidths=1.3, zorder=7); cl.set_clip_path(m.clip)
            for tx in m.ax.clabel(cl, fmt="%d", fontsize=11.5, inline=True):
                tx.set_path_effects(m._halo(3)); tx.set_fontweight("bold"); tx.set_clip_path(m.clip)
            m.legend("Pressure (mb)", [(f"{a} – {a + 4}", c) for a, c in zip(lv, cmap) if a + 4 > Z.min() and a < Z.max()][::-1], o.note)
        else:
            if kind == "dew":
                lv, cols = [-40, 0, 10, 20, 30, 40, 50, 55, 60, 65, 70, 75, 90], DEW_C
            else:
                lv, cols = list(range(-40, 121, 10)), TEMP_C
            cf = m.ax.contourf(X, Y, np.clip(Z, lv[0] + .1, lv[-1] - .1), levels=lv, colors=cols, zorder=3); cf.set_clip_path(m.clip); station_values(m, pts, "{:.0f}")
            m.legend({"dew": "Dew point (°F)", "feels": "Feels like (°F)"}.get(kind, "Temperature (°F)"), [(f"{a} to {b}", c) for a, b, c in zip(lv, lv[1:], cols) if b > Z.min() and a < Z.max()][::-1], o.note)
        m.ax.set_xlim(m.ext[0], m.ext[2]); m.ax.set_ylim(m.ext[1], m.ext[3])
        m.sites(o.site); m.save(o.out, "National Weather Service airport observations; colors are estimated between stations", stamp(t))
    return run


def matplotlib_ramp(cols, n):
    from matplotlib.colors import LinearSegmentedColormap, to_hex
    c = LinearSegmentedColormap.from_list("r", cols); return [to_hex(c(i / (n - 1))) for i in range(n)]


def past7(kind):
    """Past 7 days at climate stations (NOAA Regional Climate Centers): departure from normal, or the lowest low."""
    def run(o):
        states = "AL AZ AR CA CO CT DE DC FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY"
        el = {"name": "avgt", "interval": "dly", "duration": 7, "reduce": "mean", "normal": "departure", "maxmissing": 1} if kind == "dep" else {"name": "mint", "interval": "dly", "duration": 7, "reduce": "min", "maxmissing": 1}
        pts = []
        for back in (1, 2):
            d = (datetime.now(CT) - timedelta(days=back)).date(); q = {"state": states.replace(" ", ","), "sdate": f"{d}", "edate": f"{d}", "meta": "ll", "elems": [el]}; pts = []
            for x in json.loads(get("https://data.rcc-acis.org/MultiStnData?params=" + urllib.parse.quote(json.dumps(q)), f"acis7_{kind}.json", tries=1, wait=420)).get("data", []):
                try:
                    v = x["data"][0]; v = v[0] if isinstance(v, list) else v; pts.append((*x["meta"]["ll"], float(v)))
                except (ValueError, KeyError, TypeError, IndexError):
                    pass
            if len(pts) > 1500:
                break
        if len(pts) < 1000:
            raise NoData(f"Past 7 days: only {len(pts)} stations reported")
        pts = drop_bad(pts, 10 if kind == "dep" else 18); span_ = f"{d - timedelta(days=6):%B %-d} – {d:%B %-d, %Y}"
        m = Map("Temperature Departure, Past 7 Days" if kind == "dep" else "Lowest Temperature, Past 7 Days", span_, o.region, bool(FIX)); X, Y, Z = surface(m, pts, 2.2)
        lv, cols = (DEP_L, DEP_C) if kind == "dep" else (list(range(-40, 121, 10)), TEMP_C)
        cf = m.ax.contourf(X, Y, np.clip(Z, lv[0] + .1, lv[-1] - .1), levels=lv, colors=cols, zorder=3); cf.set_clip_path(m.clip); station_values(m, pts, "{:+.0f}" if kind == "dep" else "{:.0f}")
        if kind == "dep":
            m.legend("Departure (°F)", list(zip(DEP_LAB, cols))[::-1], o.note)
        else:
            m.legend("Lowest temperature (°F)", [(f"{a} to {b}", c) for a, b, c in zip(lv, lv[1:], cols) if b > Z.min() and a < Z.max()][::-1], o.note)
        m.ax.set_xlim(m.ext[0], m.ext[2]); m.ax.set_ylim(m.ext[1], m.ext[3])
        m.sites(o.site); m.save(o.out, "NOAA Regional Climate Centers (ACIS) stations" + ("; normals 1991–2020" if kind == "dep" else "") + "; colors are estimated between stations", None)
    return run


# ------------------------------------------------------------------ jet stream
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{0:%Y%m%d}/{0:%H}/atmos/gfs.t{0:%H}z.pgrb2.0p50.f{1:03d}"
JET_L, JET_C = [80, 100, 120, 140, 160, 180, 400], ["#d5e9f2", "#a0cde2", "#5fa6cc", "#3173ab", "#5a3f98", "#a12f77"]


def jet(n, na=False):
    """250 mb winds at 18Z from the NOAA GFS model, for the n-th day from the next 18Z."""
    def run(o):
        from scipy.ndimage import map_coordinates, gaussian_filter
        from pyproj import Transformer
        now = datetime.now(timezone.utc); t = now.replace(hour=18, minute=0, second=0, microsecond=0)
        if now - t > timedelta(hours=2):
            t += timedelta(days=1)
        t += timedelta(days=n - 1); c0 = (now - timedelta(hours=4)).replace(minute=0, second=0, microsecond=0); c0 -= timedelta(hours=c0.hour % 6); err = None
        for back in range(0, 25, 6):
            cyc = c0 - timedelta(hours=back); url = GFS.format(cyc, int((t - cyc).total_seconds() // 3600))
            try:
                idx = [x.split(":") for x in get(url + ".idx", "gfs.idx").decode().splitlines()]
                uv = []
                for var in ("UGRD", "VGRD"):
                    i = next(i for i, x in enumerate(idx) if x[3] == var and x[4] == "250 mb")
                    uv.append(read_grib(get(url, f"gfs_{var}.grb2", f"{idx[i][1]}-{int(idx[i + 1][1]) - 1}"))[1][0])
                break
            except (NoData, StopIteration, IndexError) as e:
                err = e
        else:
            raise NoData(f"Jet stream: no GFS forecast for {t:%B %-d} ({err})")
        if uv[0][1] != t and not FIX:
            raise NoData(f"Jet stream: file is for {stamp(uv[0][1])}, not {stamp(t)}")
        u, v = (x[2] * 2.23694 for x in uv)                                # m/s to mph, rows from 90N, columns from 0E
        local = t.astimezone(CT); where = "North America" if na else "U.S."; o.title = f"{local:%A, %B %-d}: Jet stream, {where}"
        m = Map(f"{local:%A, %B %-d}: {where} Jet Stream", f"Winds near 34,000 feet (250 mb), {local:%-I %p} CT", o.region, bool(FIX), na)
        x0, y0, x1, y1 = m.ext; X, Y = np.meshgrid(np.linspace(x0, x1, 260), np.linspace(y0, y1, 150))
        from basemap import NA_CRS, T as T_US, T_NA
        T = T_NA if na else T_US; inv = Transformer.from_crs(NA_CRS if na else "EPSG:5070", "EPSG:4326", always_xy=True); lon, lat = inv.transform(X, Y)
        at = lambda g: map_coordinates(np.hstack([g, g[:, :1]]), [(90 - lat) * 2, (lon % 360) * 2], order=1)
        U, V = at(u), at(v); sp = gaussian_filter(np.hypot(U, V), 1)
        if not 60 < np.hypot(u, v).max() < 330:
            raise NoData(f"Jet stream: peak wind of {np.hypot(u, v).max():.0f} mph looks wrong")
        # turn east/north winds into map directions
        e = .05; ex, ey = T.transform(lon + e / np.cos(np.radians(lat)), lat); nx, ny = T.transform(lon, lat + e)
        ux, uy, vx, vy = ex - X, ey - Y, nx - X, ny - Y; su, sv = np.hypot(ux, uy), np.hypot(vx, vy)
        mx, my = U * ux / su + V * vx / sv, U * uy / su + V * vy / sv
        m.ax.contourf(X, Y, np.minimum(sp, 399), levels=JET_L, colors=JET_C, zorder=3, alpha=.9)
        weak = sp < 70
        m.ax.streamplot(X, Y, np.ma.array(mx, mask=weak), np.ma.array(my, mask=weak), color=INK, linewidth=np.clip(sp / 70, 1.1, 2.4), density=(.75, .5), minlength=.15, arrowsize=1.9, arrowstyle="-|>", zorder=8) if (~weak).sum() > 50 else None
        m.ax.set_xlim(x0, x1); m.ax.set_ylim(y0, y1)
        m.legend("Wind speed (mph)", [(f"{a} – {b}" if b < 400 else f"{a}+", c) for a, b, c in zip(JET_L, JET_L[1:], JET_C)][::-1], o.note)
        m.sites(o.site); m.save(o.out, "NOAA Global Forecast System (GFS)", stamp(cyc))
    return run


def gfs_precip(t):
    """Precipitation rate (inches per hour) with rain, snow and ice flags, and pressure (mb), at time t from the newest NOAA GFS run before it."""
    now = datetime.now(timezone.utc); c0 = (now - timedelta(hours=4)).replace(minute=0, second=0, microsecond=0); c0 -= timedelta(hours=c0.hour % 6); err = None
    for back in range(0, 49, 6):
        cyc = c0 - timedelta(hours=back); g = {}
        if cyc >= t:                                           # the rate needs at least a few hours of lead
            continue
        if err and back > 30:
            break
        url = GFS.format(cyc, int((t - cyc).total_seconds() // 3600)).replace("0p50", "0p25")
        try:
            idx = [x.split(":") for x in get(url + ".idx", "gfs_0p25.idx").decode().splitlines()]
            for key, var, lev in (("rate", "PRATE", "surface"), ("snow", "CSNOW", "surface"), ("sleet", "CICEP", "surface"), ("ice", "CFRZR", "surface"), ("rain", "CRAIN", "surface"), ("slp", "PRMSL", "mean sea level")):
                i = next(i for i, x in enumerate(idx) if x[3] == var and x[4] == lev and re.fullmatch(r"\d+ (hour|day) fcst", x[5]))      # the value at that hour, not an average
                ll, out = read_grib(get(url, f"gfs_{key}.grb2", f"{idx[i][1]}-{int(idx[i + 1][1]) - 1}"), 1440); g[key] = out[0][2]
                if out[0][1] != t and not FIX:
                    raise NoData(f"file is for {stamp(out[0][1])}, not {stamp(t)}")
                if g[key].shape != (721, 1440) or abs(ll[1][0, 0] - 90) > .01 or abs(ll[0][0, 0]) > .01:
                    raise NoData("the model grid has changed")
            break
        except (NoData, StopIteration, IndexError) as e:
            err = e
    else:
        err = err or "no run"; g = {}
    if len(g) < 6:
        raise NoData(f"TV forecast: no GFS precipitation for {stamp(t)} ({err})")
    rate = g["rate"] * 141.732                                 # mm per second to inches per hour
    if not (rate.min() >= -.01 and rate.max() < 20 and 85000 < g["slp"].min() and g["slp"].max() < 110000):
        raise NoData("TV forecast: the model values look wrong")
    return cyc, (rate, g["rain"], g["snow"], np.maximum(g["sleet"], g["ice"])), g["slp"] / 100


def tv_page(o, d, lines=False):
    """Base map and precipitation for a TV-style map on date d, at the 12Z time of NOAA's fronts."""
    import tv
    t = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc); cyc, grids_, slp = gfs_precip(t); hour = f"{t.astimezone(CT):%-I %p} CT"
    m = Map("National Forecast", f"{d:%A, %B %-d, %Y}  ·  {hour}", o.region, bool(FIX)); tv.precip(m, *grids_); tv.legend(m, hour, lines)
    if lines:
        tv.wind_lines(m, slp)
    o.title = f"{d:%A, %B %-d}: TV style" + (" with pressure arrows" if lines else "")
    return m, cyc


def tv_save(m, o, cyc, lines=False):
    import tv
    tv.clear_numbers(m)
    m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center (fronts); NOAA GFS model (precipitation" + (", pressure)" if lines else ")"), stamp(cyc))


def amount(o, title, sub, lon, lat, v, levels, colors, unit, source, updated, city=None, nws=False):
    """Draw a filled-amount map from a grid. nws: white where there is none, and city labels kept off the colors."""
    if not np.isfinite(v).any() or np.nanmin(v) < -1 or np.nanmax(v) > levels[-1] * 4:
        raise NoData(f"{title}: values look wrong ({np.nanmin(v):.1f} to {np.nanmax(v):.1f} {unit})")
    m = Map(title, sub, o.region, bool(FIX))
    if nws:
        m.clip.set_facecolor("white")
    m.contour(lon, lat, np.where(np.isfinite(v), np.minimum(v, levels[-1] * .999), 0), levels, colors)
    if np.count_nonzero(np.nan_to_num(v) >= levels[0]) < 25:
        m.text(-97, 39.5, "No accumulation of note", fontsize=20, color="#5a6b80")
    if city:
        city_values(m, lon, lat, v, *city, names=True, outside=nws)
    items = [(f"{levels[i]:g} – {levels[i + 1]:g}" if i + 2 < len(levels) else f"{levels[i]:g}+", c) for i, c in enumerate(colors)]
    if nws:
        items = [("0", "white"), (f"< {levels[1]:g}", colors[0])] + items[1:]
    m.legend(unit[0].upper() + unit[1:], items[::-1], o.note); m.sites(o.site); m.save(o.out, source, updated)


def patch_negatives(a, name, most=50):
    """Amounts can't be negative, but NOAA's grids sometimes hold a few impossible cells (e.g. -6351 mm of ice).
    Replace a handful with the middle value of their good neighbors. If there are more, leave them so the map is rejected."""
    a = np.array(a, dtype=float); bad = a < 0; n = int(bad.sum())
    if not n or n > most:
        return a
    print(f"PATCHED {name}: {n} impossible cells, lowest {np.nanmin(a):.1f}", flush=True)
    good = np.where(bad, np.nan, a)
    for y, x in zip(*np.nonzero(bad)):
        near = good[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
        a[y, x] = np.nanmedian(near) if np.isfinite(near).any() else np.nan
    return a


def total(name, what, levels, colors, scale, unit, how, city=None, nws=False):
    def run(o):
        (lon, lat), gs = grids(name); now = datetime.now(timezone.utc)
        gs = [g for g in gs if now < g[1] <= now + timedelta(hours=72)]
        if not gs:
            raise NoData(f"{what}: no current forecast periods")
        if gs[-1][1] < now + timedelta(hours=40):
            raise NoData(f"{what}: the file only reaches {stamp(gs[-1][1])}")
        v = (np.nansum if how == "sum" else np.nanmax)(np.stack([patch_negatives(g[2], name) for g in gs]), axis=0) * scale
        amount(o, what, f"Now through {stamp(gs[-1][1])}", lon, lat, v, levels, colors, unit, "National Weather Service gridded forecast (NDFD)", stamp(max(g[0] for g in gs)), city, nws)
    return run


# ------------------------------------------------------------------ 12-day upper-air pattern (GEFS ensemble average)
GEFS = "https://noaa-gefs-pds.s3.amazonaws.com/gefs.{0:%Y%m%d}/{0:%H}/atmos/pgrb2ap5/geavg.t{0:%H}z.pgrb2a.0p50.f{1:03d}"
ANOM_L = [-600, -360, -300, -240, -180, -120, -60, 60, 120, 180, 240, 300, 360, 600]
ANOM_C = ["#12305f", "#1f4e8c", "#3a73b3", "#6a9ccb", "#9fc3e0", "#d0e2f0", "#f7f7f5", "#fbe0cc", "#f5bd9a", "#ea9268", "#d9663f", "#b93d24", "#8a1d14"]
_ens = {}


def ens_start():
    """Newest GEFS cycle that is complete through the last frame, and the first 18Z frame."""
    if not _ens:
        now = datetime.now(timezone.utc); t = now.replace(hour=18, minute=0, second=0, microsecond=0)
        if now - t > timedelta(hours=2):
            t += timedelta(days=1)
        c0 = (now - timedelta(hours=4)).replace(minute=0, second=0, microsecond=0); c0 -= timedelta(hours=c0.hour % 6); err = None
        for back in range(0, 31, 6):
            c = c0 - timedelta(hours=back)
            try:
                get(GEFS.format(c, int((t + timedelta(days=11) - c).total_seconds() // 3600)) + ".idx", tries=1); _ens.update(cyc=c, t=t); break
            except NoData as e:
                err = e
        else:
            raise NoData(f"GEFS: no complete run found ({err})")
    return _ens["cyc"], _ens["t"]


def pattern(n):
    """500 mb heights and their departure from the 1991-2020 average, with the 250 mb jet stream on top."""
    def run(o):
        from scipy.ndimage import gaussian_filter, map_coordinates
        from pyproj import Transformer
        from basemap import HERE, NA_CRS, T_NA
        cyc, t0 = ens_start(); t = t0 + timedelta(days=n - 1); url = GEFS.format(cyc, int((t - cyc).total_seconds() // 3600))
        idx = [x.split(":") for x in get(url + ".idx").decode().splitlines()]; f = []
        for var, lev in (("HGT", "500 mb"), ("UGRD", "250 mb"), ("VGRD", "250 mb")):
            i = next((i for i, x in enumerate(idx) if x[3] == var and x[4] == lev), None)
            if i is None:
                raise NoData(f"GEFS: {var} at {lev} is missing")
            end = int(idx[i + 1][1]) - 1 if i + 1 < len(idx) else ""
            x = read_grib(get(url, span=f"{idx[i][1]}-{end}"))[1][0]
            if x[1] != t:
                raise NoData(f"GEFS: file is for {stamp(x[1])}, not {stamp(t)}")
            f.append(x[2])
        z, u, v = f[0], f[1] * 2.23694, f[2] * 2.23694
        if not 4400 < np.nanmin(z) < np.nanmax(z) < 6200:
            raise NoData("GEFS: 500 mb heights out of range")
        local = t.astimezone(CT); o.title = f"{local:%A, %B %-d}: Jet stream pattern"
        m = Map(f"{local:%A, %B %-d}: Jet Stream Pattern", f"Ensemble average, {local:%-I %p} CT  ·  Black lines: jet stream cores of 100+ mph  ·  Red: 500 mb heights above normal  ·  Blue: below normal", None, False, True, True)
        x0, y0, x1, y1 = m.ext; X, Y = np.meshgrid(np.linspace(x0, x1, 400), np.linspace(y0, y1, 180)); lon, lat = Transformer.from_crs(NA_CRS, "EPSG:4326", always_xy=True).transform(X, Y)
        at = lambda g, k: map_coordinates(np.hstack([g, g[:, :1]]), [(90 - lat) * k, (lon % 360) * k], order=1, mode="nearest")
        c = np.load(os.path.join(HERE, "data", "z500_normal.npz"))["z"].astype(float)          # every 5 days, 2.5 degree grid
        q = (t.timetuple().tm_yday - 1) / 5; a = int(q) % 73; w = q - int(q); normal = at((1 - w) * c[a] + w * c[(a + 1) % 73], .4)
        Z = gaussian_filter(at(z, 2), 1.2); dep = Z - normal; U, V = at(u, 2), at(v, 2); sp = gaussian_filter(np.hypot(U, V), 1.5)
        if abs(dep.mean()) > 200:
            raise NoData(f"GEFS: height departures look wrong (average {dep.mean():.0f} m)")
        m.ax.contourf(X, Y, np.clip(dep, -599, 599), levels=ANOM_L, colors=ANOM_C, zorder=3)
        cl = m.ax.contour(X, Y, Z / 10, levels=range(480, 601, 6), colors="#5b6776", linewidths=1, zorder=7)
        for tx in m.ax.clabel(cl, fmt="%d", fontsize=10, inline=True):
            tx.set_path_effects(m._halo(2.5))
        from basemap import pe
        e = .05; ex, ey = T_NA.transform(lon + e / np.cos(np.radians(lat)), lat); nx, ny = T_NA.transform(lon, lat + e)
        ux, uy, vx, vy = ex - X, ey - Y, nx - X, ny - Y; su, sv = np.hypot(ux, uy), np.hypot(vx, vy); weak = sp < 100
        if (~weak).sum() > 40:
            st = m.ax.streamplot(X, Y, np.ma.array(U * ux / su + V * vx / sv, mask=weak), np.ma.array(U * uy / su + V * vy / sv, mask=weak), color="#111111", linewidth=3.8, density=(.9, .5), minlength=.06, arrowsize=2.4, arrowstyle="-|>", zorder=10)
            st.lines.set_path_effects([pe.withStroke(linewidth=5.5, foreground="white"), pe.Normal()])
        # H and L at the middle of each sizable area 180+ meters above or below normal
        from scipy.ndimage import center_of_mass, label
        cell = (X[0, 1] - X[0, 0]) * (Y[1, 0] - Y[0, 0])
        for ch, d, col in (("H", dep, "#1d4ed8"), ("L", -dep, "#c81e1e")):
            lab, k = label(d >= 180)
            for q in range(1, k + 1):
                on = lab == q
                if on.sum() * cell < 1.5e11:
                    continue
                cy, cx = center_of_mass(np.where(on, d - 150, 0))
                if not on[int(round(cy)), int(round(cx))]:                       # curved area: use its strongest point
                    cy, cx = np.unravel_index(np.where(on, d, -1e9).argmax(), d.shape)
                px = np.clip(X[0, int(round(cx))], x0 + .03 * (x1 - x0), x1 - .03 * (x1 - x0)); py = np.clip(Y[int(round(cy)), 0], y0 + .05 * (y1 - y0), y1 - .05 * (y1 - y0))
                m.ax.text(px, py, ch, fontsize=38, weight="bold", color=col, ha="center", va="center", path_effects=m._halo(5), zorder=14)
        m.ax.set_xlim(x0, x1); m.ax.set_ylim(y0, y1)
        m.save(o.out, "NOAA Global Ensemble Forecast System (GEFS); normals from NCEP/NCAR Reanalysis, 1991–2020", stamp(cyc))
    return run


# ------------------------------------------------------------------ running totals, days 1 to 7
WPC5 = "https://ftp-wpc.ncep.noaa.gov/5km_qpf/p24m_{0:%Y%m%d%H}f{1:03d}.grb"
NBM = "https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{0:%Y%m%d}/{0:%H}/core/blend.t{0:%H}z.core.f{1:03d}.co.grib2"
_running = {}


def running(kind):
    """Running totals in inches after 1 to 7 days: (cycle, lon, lat, [7 grids]). Rain: WPC. Snow: National Blend of Models."""
    if kind in _running:
        return _running[kind]
    now = datetime.now(timezone.utc); c0 = now.replace(minute=0, second=0, microsecond=0); step = 12 if kind == "rain" else 6; c0 -= timedelta(hours=c0.hour % step); err = None
    for back in range(0, 25, step):
        cyc = c0 - timedelta(hours=back)
        try:
            days = []
            for n in range(7, 0, -1):                                       # day 7 first: it is the last to be posted
                if kind == "rain":
                    parts = [(read_grib(get(WPC5.format(cyc, 24 * n), f"p24m_{n}.grb", tries=2)), cyc + timedelta(hours=24 * n), 1 / 25.4)]
                else:
                    parts = []
                    for h in range(24 * n - 18, 24 * n + 1, 6):
                        url = NBM.format(cyc, h); idx = [x.split(":") for x in get(url + ".idx", f"nbm_{h}.idx", tries=2).decode().splitlines()]
                        i = next((i for i, x in enumerate(idx) if x[3] == "ASNOW" and x[5] == f"{h - 6}-{h} hour acc fcst" and not "".join(x[6:]).strip()), None)
                        if i is None:
                            raise NoData(f"no 6-hour snowfall at hour {h}")
                        end = int(idx[i + 1][1]) - 1 if i + 1 < len(idx) else ""
                        parts.append((read_grib(get(url, f"nbm_{h}.grb2", f"{idx[i][1]}-{end}")), cyc + timedelta(hours=h), 39.3701))
                tot = 0
                for (ll, out), end, k in parts:
                    if not FIX and out[0][1] != end:
                        raise NoData(f"a period ends {stamp(out[0][1])}, expected {stamp(end)}")
                    tot = tot + out[0][2] * k
                days.insert(0, tot)
            res = np.cumsum(np.stack(days), axis=0); _running[kind] = (cyc, *ll, res); return _running[kind]
        except NoData as e:
            err = e
    raise NoData(f"7-day {kind} totals: {err}")


def steady_cities(m, lon, lat, v, last, least, fmt):
    """Label cities chosen from the 7-day total (largest first), so the same ones appear in every frame of a loop."""
    from basemap import CITIES, T
    from shapely.geometry import Point
    rows = []
    for c, la, lo in CITIES:
        x, y = T.transform(lo, la)
        if m.land.buffer(10000).contains(Point(x, y)):
            i = np.unravel_index(np.nanargmin((lat - la) ** 2 + ((lon - lo) * np.cos(np.radians(la))) ** 2), lat.shape)
            if np.isfinite(last[i]) and (last[i] >= least or m.region):
                rows.append((last[i], v[i], c, la, lo, x, y))
    done, w = [], m.ext[2] - m.ext[0]
    for z, now_, c, la, lo, x, y in sorted(rows, reverse=True):
        lab = f"{c} {fmt.format(now_)}"; half = (len(c) + 5) * w * .0040
        if len(done) >= 22 or any(abs(x - a) < half + h + w * .004 and abs(y - b) < w * .024 for a, b, h in done):
            continue
        done.append((x, y, half))
        if m.region:
            m.text(lo, la, fmt.format(now_), fontsize=13, va="top")
        elif float(fmt.format(now_)) > 0:
            m.point(lo, la, INK, 4.5, z=12); m.text(lo, la, lab, fontsize=11, va="bottom")


def accum(kind, n):
    def run(o):
        cyc, lon, lat, tot = running(kind); v, end = tot[n - 1], cyc + timedelta(hours=24 * n); span_ = "Day 1" if n == 1 else f"Days 1–{n}"
        rain = kind == "rain"; name = "Rainfall" if rain else "Snowfall"; o.title = f"{name} total, {span_.lower()}"
        if not np.isfinite(v).any() or np.nanmin(v) < -.1 or np.nanmax(v) > (45 if rain else 250):
            raise NoData(f"{o.title}: values look wrong ({np.nanmin(v):.1f} to {np.nanmax(v):.1f} inches)")
        lv, cols = ([k for k, _ in QPF] + [60], [c for _, c in QPF]) if rain else (SNOW_L[:-1] + [300], SNOW_C)
        m = Map(f"{name} Forecast Total, {span_}", f"{stamp(cyc)} to {stamp(end)}", o.region, bool(FIX))
        m.contour(lon, lat, np.where(np.isfinite(v), np.minimum(v, lv[-1] * .999), 0), lv, cols)
        steady_cities(m, lon, lat, v, tot[6], 1, "{:.1f}")
        m.legend("Rain and melted snow\n(inches)" if rain else "Inches", [(f"{a:g} – {b:g}" if i + 1 < len(cols) else f"{a:g}+", c) for i, (a, b, c) in enumerate(zip(lv, lv[1:], cols))][::-1], o.note)
        m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center" if rain else "NOAA National Blend of Models", stamp(cyc))
    return run


# ------------------------------------------------------------------ observed snow
def read_nc(raw):
    """NOHRSC season file (NetCDF, regular latitude/longitude grid), in inches."""
    from netCDF4 import Dataset
    ds = Dataset("season.nc", memory=raw); g = {k.lower(): k for k in ds.variables}
    lon, lat = (np.ma.filled(ds[g.get(a) or g[b]][:], np.nan).astype(float) for a, b in (("lon", "longitude"), ("lat", "latitude")))
    var = next(x for x in ds.variables.values() if x.ndim == 2 and x.shape == (lat.size, lon.size))
    unit = str(getattr(var, "units", "")).lower()
    k = {"m": 39.3701, "meters": 39.3701, "meter": 39.3701, "inches": 1, "in": 1, "mm": .0393701}.get(unit)
    if not k:
        raise NoData(f"Season snowfall: unknown units '{unit}'")
    v = np.ma.filled(var[:].astype(float), np.nan) * k; v[v < 0] = np.nan
    return *np.meshgrid(lon, lat), v


def snowfall(kind):
    """NOHRSC National Snowfall Analysis: '24h', '48h', '72h' or 'season'."""
    def run(o):
        # pick the newest file in NOAA's own folder listing
        now = datetime.now(timezone.utc); found = []
        pat = r"sfav2_CONUS_(\d{10})_to_(\d{10})\.nc" if kind == "season" else rf"sfav2_CONUS_({kind})_(\d{{10}})\w*\.grb2"
        for m0 in dict.fromkeys(f"{now - timedelta(days=d):%Y%m}" for d in (0, 2)):
            u = f"https://www.nohrsc.noaa.gov/snowfall/data/{m0}/"
            try:
                found += [(m.group(2), m.group(1), u + m.group(0)) for m in re.finditer(pat, get(u, f"sf_{kind}.txt").decode("utf8", "replace"))]
            except NoData:
                pass
        if not found:
            raise NoData(f"Snowfall {kind}: no data file is listed by NOAA")
        end, start, u = max(found); t = datetime.strptime(end, "%Y%m%d%H").replace(tzinfo=timezone.utc)
        if now - t > timedelta(hours=48):
            raise NoData(f"Snowfall {kind}: newest file is from {stamp(t)}")
        raw = get(u, f"sfav2_{kind}.grb2")
        if kind == "season":
            lon, lat, v = read_nc(raw)
        else:
            (lon, lat), out = read_grib(raw); v = out[0][2] * 39.3701
        if kind == "season":
            amount(o, "Season Snowfall", f"{datetime.strptime(start, '%Y%m%d%H'):%B %-d} through {stamp(t)}", lon, lat, v, SEASON_L, SNOW_C, "inches", "NOAA NOHRSC National Snowfall Analysis", stamp(t), ("{:.0f}", .5))
        else:
            h = int(kind[:-1]); amount(o, f"{h}-Hour Snowfall", f"{stamp(t - timedelta(hours=h))} to {stamp(t)}", lon, lat, v, NWS_SNOW_L, NWS_SNOW_C, "inches", "NOAA NOHRSC National Snowfall Analysis", stamp(t), ("{:.1f}", .1), nws=True)
    return run


def snowfall_week(o):
    """Past 7 days of snowfall: the seven daily NOHRSC analyses ending at the newest 12Z, added up."""
    now = datetime.now(timezone.utc); files = {}
    for m0 in dict.fromkeys(f"{now - timedelta(days=d):%Y%m}" for d in range(0, 10)):
        u = f"https://www.nohrsc.noaa.gov/snowfall/data/{m0}/"
        try:
            for m in re.finditer(r"sfav2_CONUS_24h_(\d{10})\w*\.grb2", get(u, "sf_24h.txt").decode("utf8", "replace")):
                files[datetime.strptime(m.group(1), "%Y%m%d%H").replace(tzinfo=timezone.utc)] = u + m.group(0)
        except NoData:
            pass
    ends = sorted(t for t in files if t.hour == 12 and now - t < timedelta(hours=60) and all(t - timedelta(days=k) in files for k in range(7)))
    if not ends:
        raise NoData("7-day snowfall: NOAA doesn't list seven daily files in a row")
    t = ends[-1]; tot = None
    for k in range(7):
        ll, out = read_grib(get(files[t - timedelta(days=k)], f"sf24_{k}.grb2")); v = np.ma.filled(np.ma.masked_invalid(out[0][2]), np.nan) * 39.3701
        if tot is not None and v.shape != tot.shape:
            raise NoData("7-day snowfall: the daily grids don't match")
        tot = v if tot is None else tot + v
    if not 0 <= np.nanmax(tot) < 400:
        raise NoData("7-day snowfall: values look wrong")
    amount(o, "7-Day Snowfall", f"{stamp(t - timedelta(days=7))} to {stamp(t)}", *ll, tot, NWS_SNOW_L[:-1] + [400], NWS_SNOW_C, "inches", "NOAA NOHRSC National Snowfall Analysis", stamp(t), ("{:.1f}", .1), nws=True)


# ------------------------------------------------------------------ observed precipitation and its departure from normal
PERIODS = {"1": ("1day", 1, "Past 24 Hours"), "3": ("last3days", 3, "Past 3 Days"), "5": ("last5days", 5, "Past 5 Days"), "7": ("last7days", 7, "Past 7 Days"),
           "30": ("last30days", 30, "Past 30 Days"), "60": ("last60days", 60, "Past 60 Days"), "90": ("last90days", 90, "Past 90 Days"), "ytd": ("ytd", 0, "Year to Date")}
WET_C = [c for _, c in QPF]
WET_L = {"short": [.01, .1, .25, .5, .75, 1, 1.5, 2, 3, 4, 5, 7, 10, 15, 60], "long": [.1, .25, .5, 1, 2, 3, 4, 6, 8, 10, 12, 15, 20, 30, 120], "ytd": [.5, 2, 5, 8, 12, 16, 20, 25, 30, 40, 50, 60, 80, 100, 300]}
DRYWET = ["#543005", "#8c510a", "#bf812d", "#dfc27d", "#f3e4bf", "#f1f3f4", "#cfe9d2", "#93cf9f", "#4fa96b", "#1d7a45", "#00441b"]
DEPP_L = {"short": [.1, .5, 1, 2, 4], "long": [.5, 1, 2, 4, 8], "ytd": [1, 3, 6, 10, 15]}


def stage4(name, d):
    """One NOAA observed precipitation file ending 12Z on date d: longitude, latitude and its grids in inches."""
    from netCDF4 import Dataset
    from pyproj import Proj
    raw = get(f"https://water.noaa.gov/resources/downloads/precip/stageIV/{d:%Y/%m/%d}/nws_precip_{name}_{d:%Y%m%d}_conus.nc", f"st4_{name}.nc", tries=2)
    ds = Dataset("p.nc", memory=raw); low = {k.lower(): v for k, v in ds.variables.items()}; x, y = low.get("x"), low.get("y"); out = {}
    if x is None or y is None:
        raise NoData(f"Precipitation {name}: no x and y in the file, only {', '.join(low)}")
    x, y = np.asarray(x[:], float), np.asarray(y[:], float)
    for k, v in low.items():
        if v.shape[-2:] == (y.size, x.size):
            unit = str(getattr(v, "units", "inches")).lower()
            a = np.ma.filled(np.ma.masked_invalid(v[:].astype(float)), np.nan).reshape(y.size, x.size); a[a <= -999] = np.nan
            out[k] = a * (.0393701 if unit in ("mm", "millimeters", "millimeter") else 1)
    if "observation" not in out:
        raise NoData(f"Precipitation {name}: no observations in the file, only {', '.join(low)}")
    out["observation"][out["observation"] < 0] = np.nan
    lon, lat = Proj("+proj=stere +lat_0=90 +lat_ts=60 +lon_0=-105 +R=6371200")(*np.meshgrid(x, y), inverse=True)
    if not (-140 < lon.min() < -118 and -70 < lon.max() < -50 and 15 < lat.min() < 26 and 48 < lat.max() < 65):
        raise NoData(f"Precipitation {name}: the grid is in the wrong place")
    return lon, lat, out


def rain_past(key, dep):
    """Observed precipitation (NOAA Stage IV) over a past period, or its departure from the NOAA file's own normals."""
    name, days, label = PERIODS[key]; size = "ytd" if key == "ytd" else "short" if days <= 7 else "long"

    def run(o):
        now = datetime.now(timezone.utc); err = None
        for back in (0, 1, 2):                             # the new day's files appear in the late morning
            d = (now - timedelta(days=back)).date()
            try:
                lon, lat, g = stage4(name, d); break
            except NoData as e:
                err = e
        else:
            raise err
        obs = g["observation"]; end = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc)
        start = datetime(d.year, 1, 1, 12, tzinfo=timezone.utc) if key == "ytd" else end - timedelta(days=days)
        sub = f"{start.astimezone(CT):%B %-d, %Y} through {end.astimezone(CT):%B %-d, %Y, %-I %p} CT" if days != 1 else f"{stamp(start)} to {stamp(end)}"
        src, upd = "NOAA National Weather Service observed precipitation (Stage IV)", stamp(end)
        if np.isfinite(obs).sum() < 100000 or np.nanmax(obs) > 400:
            raise NoData(f"Precipitation {name}: values look wrong")
        if not dep:
            return amount(o, f"Precipitation, {label}", sub, lon, lat, np.minimum(obs, WET_L[size][-1]), WET_L[size], WET_C, "rain and melted snow\n(inches)", src, upd, ("{:.1f}", .1))
        has = lambda k: k in g and np.isfinite(g[k]).sum() > 100000
        if has("normal"):
            norm = g["normal"]
        elif days in (3, 5):                               # the normals in these files are empty: add up the daily ones
            norm = sum(stage4("1day", d - timedelta(days=i))[2].get("normal", np.nan) for i in range(days))
        else:
            norm = np.full_like(obs, np.nan)
        norm = np.where(norm < 0, np.nan, norm); v = obs - norm
        if np.isfinite(v).sum() < 100000:
            raise NoData(f"Precipitation {name}: no normals in the file ({', '.join(g)})")
        if has("normal") and has("departure_from_normal") and np.nanpercentile(abs(v - g["departure_from_normal"]), 95) > .1:
            raise NoData(f"Precipitation {name}: the departures don't match NOAA's own")
        L = DEPP_L[size]; lv = [-999, *[-x for x in L[::-1]], *L, 999]; m = Map(f"Precipitation Departure, {label}", sub, o.region, bool(FIX))
        m.contour(lon, lat, np.ma.masked_invalid(np.clip(v, -998, 998)), lv, DRYWET); city_values(m, lon, lat, v, "{:+.1f}")
        lab = [f"More than {L[-1]:g} below"] + [f"{a:g} to {b:g} below" for a, b in zip(L[-2::-1], L[:0:-1])] + [f"Within {L[0]:g} of normal"] + [f"{a:g} to {b:g} above" for a, b in zip(L, L[1:])] + [f"More than {L[-1]:g} above"]
        m.legend("Departure from normal\n(inches)", list(zip(lab, DRYWET))[::-1], o.note); m.sites(o.site); m.save(o.out, src + " and its normals", upd)
    return run


_snodas = {}


def snodas(code, title, levels, colors, scale, unit, city=None):
    """NOHRSC daily snow model (SNODAS): 1036 depth, 1034 water equivalent, 1044 melt."""
    def run(o):
        import gzip, io, tarfile
        if not _snodas:
            err = None
            for back in (0, 1, 2):
                d = datetime.now(timezone.utc) - timedelta(days=back)
                try:
                    _snodas.update(d=d, tar=get(f"https://noaadata.apps.nsidc.org/NOAA/G02158/masked/{d:%Y}/{d:%m_%b}/SNODAS_{d:%Y%m%d}.tar", "snodas.tar")); break
                except NoData as e:
                    err = e
            else:
                raise err
        with tarfile.open(fileobj=io.BytesIO(_snodas["tar"])) as tf:
            n = next((n for n in tf.getnames() if f"ssmv1{code}" in n and n.endswith(".dat.gz")), None)
            if not n:
                raise NoData(f"{title}: product {code} is not in the file")
            raw = np.frombuffer(gzip.decompress(tf.extractfile(n).read()), ">i2")
        if raw.size != 3351 * 6935:
            raise NoData(f"{title}: unexpected grid size {raw.size}")
        v = raw.reshape(3351, 6935)[::5, ::5].astype(float); v[v == -9999] = np.nan; v = np.minimum(v * scale, levels[-1])   # permanent ice fields hold very large values
        lon, lat = np.meshgrid(-124.7294 + np.arange(0, 6935, 5) / 120, 52.8708 - np.arange(0, 3351, 5) / 120)
        d = _snodas["d"]; sub = "24 hours ending" if code == 1044 else "As of"
        amount(o, title, f"{sub} {stamp(d.replace(hour=6, minute=0))}", lon, lat, v, levels, colors, unit, "NOAA NOHRSC Snow Data Assimilation System (SNODAS)", stamp(d.replace(hour=6, minute=0)), city)
    return run


SNOW_SITES = "KSEA KGEG KPDT KBOI KMSO KFCA KGTF KBIL KHLN KSLC KRNO KFGZ KABQ KDEN KCOS KGJT KCYS KCPR KLND KRAP KFSD KABR KBIS KFAR KGFK KINL KDLH KMSP KRST KDSM KSUX KOMA KLBF KGLD KDDC KTOP KICT KMCI KSTL KSGF KORD KMLI KPIA KMKE KGRB KMQT KANJ KAPN KGRR KDTW KFWA KIND KCVG KCMH KCLE KERI KPIT KBUF KROC KSYR KALB KBTV KCAR KBGR KPWM KCON KBOS KORH KPVD KBDL KNYC KEWR KABE KAVP KPHL KBWI KIAD KCRW KEKN KSDF KBNA KAMA KOKC".split()


def snow_departure(o):
    """Season-to-date snowfall against the 1991-2020 normal at NWS stations (NOAA Regional Climate Centers)."""
    now = datetime.now(CT); s0 = f"{now.year if now.month >= 7 else now.year - 1}-07-01"
    rows = None
    for back in (1, 2):
        d = (now - timedelta(days=back)).date()
        el = {"name": "snow", "interval": "dly", "duration": "std", "season_start": "07-01", "reduce": "sum", "maxmissing": 10}
        q = {"sids": ",".join(SNOW_SITES), "date": f"{d}", "meta": "name,ll", "elems": [el, {**el, "normal": "departure"}]}
        j = json.loads(get("https://data.rcc-acis.org/MultiStnData?params=" + urllib.parse.quote(json.dumps(q)), "acis.json"))
        rows = []
        for r in j.get("data", []):
            try:
                val = [0.0 if str(x) == "T" else float(x) for x in (r["data"][0] if isinstance(r["data"][0], list) else r["data"])]
                rows.append((r["meta"]["name"], *r["meta"]["ll"], *val))
            except (ValueError, KeyError, TypeError, IndexError):
                pass
        if len(rows) >= 40:
            break
    if len(rows) < 40:
        raise NoData(f"Snowfall departure: only {len(rows)} stations reported. {str(j)[:150]}")
    cols = [(-999, "#8a4b12", "10 or more below"), (-10, "#c98a3d", "5 to 10 below"), (-5, "#ecc88f", "1 to 5 below"), (-1, "#c9ced4", "Within 1 of normal"), (1, "#a5cdea", "1 to 5 above"), (5, "#4183be", "5 to 10 above"), (10, "#173f7a", "10 or more above")]
    m = Map("Season Snowfall Compared With Normal", f"July 1 through {d:%B %-d, %Y}, at National Weather Service stations", o.region, bool(FIX)); done = []
    from basemap import T
    for n, lo, la, tot, dep in sorted(rows, key=lambda r: -abs(r[4])):
        m.point(lo, la, [c for k, c, _ in cols if dep >= k][-1], 15, edge="#4c5b6c"); x, y = T.transform(lo, la); w = m.ext[2] - m.ext[0]
        if not any(abs(x - a) < w * .045 and abs(y - b) < w * .032 for a, b in done):
            done.append((x, y)); m.text(lo, la - .75 * (w / 4.6e6), f"{dep:+.1f}", fontsize=11, zorder=10)
    m.legend("Inches from normal", [(l, c, "dot") for _, c, l in cols[::-1]], o.note); m.sites(o.site)
    m.save(o.out, "NOAA Regional Climate Centers (ACIS); normals 1991–2020", None)


# ------------------------------------------------------------------ drought and rivers
def drought(o):
    # Maps are dated Tuesday and released Thursday morning; take the newest one out
    t = datetime.now(CT).date(); t -= timedelta(days=(t.weekday() - 1) % 7); err = None
    for d in (t, t - timedelta(days=7)):
        try:
            j = json.loads(get(f"{USDM}usdm_{d:%Y%m%d}.json", "usdm.json")); break
        except NoData as e:
            err = e
    else:
        raise err
    fs = [f for f in j.get("features", []) if f.get("geometry")]
    if not fs:
        raise NoData("Drought Monitor: the file was empty")
    props = [{k.lower(): v for k, v in f["properties"].items()} for f in fs]
    cols = [("D0 Abnormally dry", "#f7ecb5"), ("D1 Moderate drought", "#f0cf94"), ("D2 Severe drought", "#e59f4c"), ("D3 Extreme drought", "#cf4a2c"), ("D4 Exceptional drought", "#7a1420")]
    m = Map("U.S. Drought Monitor", f"Conditions as of {day(d, '%B %-d, %Y')}", o.region, bool(FIX))
    for p, f in sorted(zip(props, fs), key=lambda r: int(r[0]["dm"])):
        m.fill(f["geometry"], cols[int(p["dm"])][1], lw=.2)
    m.legend("Drought intensity", cols + [("None", "#f1f4f7")], o.note); m.sites(o.site)
    m.save(o.out, "U.S. Drought Monitor (NDMC, USDA, NOAA)", None)


def drought_outlook(lid, title, days, key):
    def run(o):
        fs = layer(f"{V}/outlooks/cpc_drought_outlk/MapServer", lid, key); t = fresh(fs, days * 24, title)
        cols = {"persistence": ("Drought continues", "#9b634a"), "improvement": ("Drought remains but improves", "#d9c7a0"), "removal": ("Drought ends", "#9dae5f"), "development": ("Drought develops", "#f2c230")}
        m = Map(title, f"Through {fs[0]['properties'].get('target') or 'the outlook period'}", o.region, bool(FIX)); n = 0
        for f in fs:
            k = str(f["properties"].get("outlook", "")).lower()
            if k in cols:
                m.fill(f["geometry"], cols[k][1]); n += 1
        if not n:
            raise NoData(f"{title}: no known categories in the data")
        m.legend("Drought tendency", [*cols.values(), ("No drought expected", "#f1f4f7")], o.note); m.sites(o.site)
        m.save(o.out, "NOAA Climate Prediction Center", stamp(t))
    return run


def rivers(o, lid=0, title="River Conditions", sub="Observed river levels at National Weather Service gauges"):
    fs = layer(f"{EV}/water/riv_gauges/MapServer", lid, "rivers"); t = fresh(fs, 12, title)
    if not any(f["properties"].get("status") == "no_flooding" for f in fs):
        raise NoData(f"{title}: no gauges with current data")
    lv = [("low_threshold", "Low water", "#8a5a1f", 6), ("action", "Near flood (action stage)", "#f5c518", 7), ("minor", "Minor flooding", "#f28c28", 9), ("moderate", "Moderate flooding", "#dc2626", 10), ("major", "Major flooding", "#9333ea", 12)]
    m = Map(title, sub, o.region, bool(FIX)); n = {}
    for f in fs:
        if str(f["properties"].get("status")) == "no_flooding":
            m.point(*f["geometry"]["coordinates"][:2], "#b9d3e6", 2.6, z=7, edge="none")
    for k, _, c, s in lv:
        n[k] = sum(m.point(*f["geometry"]["coordinates"][:2], c, s, z=9) for f in fs if f["properties"].get("status") == k)
    m.legend("Gauge status", [(f"{l}  ({n[k]})", c, "dot") for k, l, c, _ in lv[::-1]] + [("No flooding", "#b9d3e6", "dot")], o.note); m.sites(o.site)
    m.save(o.out, "NOAA National Water Prediction Service", stamp(t))


# ------------------------------------------------------------------ hazards
HAZ = [("Tornado / severe storm", r"tornado|severe thunder", "#d11f1f"), ("Flooding", r"flood|hydro", "#2f9e44"), ("Winter weather", r"winter|snow|blizzard|ice storm|freezing rain|sleet", "#2f6fd1"),
       ("Cold", r"cold|chill|freeze|frost", "#48b5c9"), ("Heat", r"heat", "#c0392b"), ("Wind", r"wind|dust", "#b8894a"), ("Fire weather", r"red flag|fire", "#e0669a"),
       ("Tropical", r"hurricane|tropical|storm surge|typhoon", "#8e44ad"), ("Fog, air quality, other", r".", "#8a97a6")]


def alerts(o, only=None, title="Active Watches, Warnings and Advisories", skip=False):
    for wait in (0, 25, 45):                 # NOAA lists no alerts for a short time while it reloads
        time.sleep(0 if FIX else wait); fs = layer(f"{EV}/WWA/watch_warn_adv/MapServer", 1, "alerts")
        if fs:
            break
    if not fs:
        raise NoData("NWS alerts: the service returned no alerts, which can't be trusted; try again in a few minutes")
    fs = [f for f in fs if not re.search(r"marine|gale|small craft|seas|rip current|surf|freezing spray|lakeshore|coastal|statement|outlook", f["properties"].get("prod_type") or "", re.I)]
    if only:
        fs = [f for f in fs if next(h[0] for h in HAZ if re.search(h[1], f["properties"].get("prod_type") or "", re.I)) in only]
        from shapely.geometry import box
        if skip and not any(shape(f["geometry"]).intersects(box(-124.7, 24.5, -67, 49.4)) for f in fs):
            raise Skip
    rank = {"advisory": (.38, 3), "watch": (.6, 3.3), "warning": (1, 3.6)}; used = {}; groups = {}
    m = Map(title, f"In effect {stamp(datetime.now(timezone.utc))}", o.region, bool(FIX))
    for f in fs:
        p = f["properties"]["prod_type"]; lvl = next((k for k in rank if k in p.lower()), "advisory")
        nm, _, c = next(h for h in HAZ if re.search(h[1], p, re.I)); g = m.fill(f["geometry"], c, rank[lvl][0], lw=.15, z=rank[lvl][1])
        if g.intersects(m.land):
            used[nm] = c; groups.setdefault(p, (c, lvl, []))[2].append(g)
    from shapely.ops import unary_union
    order = {"warning": 0, "watch": 1, "advisory": 2}; tags = []
    for p, (c, lvl, gs) in groups.items():
        # largest connected area of this alert type, within the map
        u = unary_union([g.buffer(4000) for g in gs]).intersection(m.land); parts = list(getattr(u, "geoms", [u]))
        if parts and not u.is_empty:
            parts.sort(key=lambda q: -q.area)
            for q in parts[:1] + ([q for q in parts[1:4] if q.area > 1.5e10] if skip else []):       # single-hazard maps have room for more labels
                tags.append((order[lvl], -q.area, p, c, q))
    m.tags([(p, c, g) for _, _, p, c, g in sorted(tags, key=lambda r: r[:2])])
    if not used:
        x = m.land.centroid; m.ax.text(x.x, x.y, "None in effect", fontsize=20, weight="bold", color="#5a6b80", ha="center", zorder=12)
    items = [(nm, c) for nm, _, c in HAZ if nm in used] or [("None in this area", "#f1f4f7")]
    m.legend("Hazard", items + [("Shade", None, "group"), ("Warning", "#4a5563"), ("Watch", "#929aa3"), ("Advisory", "#bbc0c6")], o.note); m.sites(o.site)
    m.save(o.out, "National Weather Service", stamp(datetime.now(timezone.utc)))


def winter(lid, title, key):
    """NWS Winter Storm Severity Index, overall impact. Layers 1-3 are single days, 4 is all three."""
    def run(o):
        fs = layer(f"{V}/outlooks/wpc_wssi/MapServer", lid, key); t = fresh(fs, 30, title)
        c = {"WINTER WEATHER AREA": ("Winter weather area", "#dbe6ee"), "MINOR": ("Minor impacts", "#f7e58b"), "MODERATE": ("Moderate impacts", "#f0973a"), "MAJOR": ("Major impacts", "#d42f35"), "EXTREME": ("Extreme impacts", "#6d479c")}
        p = fs[0]["properties"]; a, b = when(p.get("start_time")), when(p.get("end_time"))
        if not (a and b): print("NOTE wssi times", {k: p.get(k) for k in ("start_time", "end_time", "valid_time", "issue_time")}, flush=True)
        m = Map(title, f"{stamp(a)} to {stamp(b)}" if a and b else "Expected impact from snow, ice, wind and cold", o.region, bool(FIX)); seen = 0
        lv = lambda f: str(f["properties"].get("impact")).upper()
        for f in sorted((f for f in fs if lv(f) in c), key=lambda f: list(c).index(lv(f))):
            m.fill(f["geometry"], c[lv(f)][1], lw=.2); seen += 1
        if not seen:
            raise NoData(f"{title}: no known categories in the data")
        m.legend("Impact level", list(c.values())[::-1], o.note); m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center, Winter Storm Severity Index", stamp(t))
    return run


CODED = "https://www.wpc.ncep.noaa.gov/basicwx/coded_srp.txt"


def coded_fronts(d):
    """Highs, lows and fronts at 12Z on date d from NOAA's coded short-range fronts (reaches about 2 days)."""
    txt = get(CODED, "coded_srp.txt").decode("utf8", "replace")
    m = re.search(rf"VALID {d:%Y%m%d}1200Z(.*?)(?=SURFACE PROG VALID|\Z)", txt, re.S)
    if not m:
        raise NoData(f"Coded fronts: no chart for {d:%B %-d}")
    out = {"fronts": [], "H": [], "L": []}; pt = lambda t: (-int(t[3:]) / 10, int(t[:3]) / 10); key = None; groups = []
    for tok in m.group(1).split():
        if tok.isalpha():
            groups.append((tok, []))
        elif groups:
            groups[-1][1].append(tok)
    kinds = {"COLD": "cold", "WARM": "warm", "STNRY": "stationary", "OCFNT": "occluded", "TROF": "trough"}
    for key, tok in groups:
        if key in ("HIGHS", "LOWS"):
            out[key[0]] += [pt(b) for b in tok[1::2] if len(b) >= 6]
        elif key in kinds and len(tok) > 1:
            out["fronts"].append((kinds[key], [pt(t) for t in tok if len(t) >= 6]))
    if not out["fronts"]:
        raise NoData(f"Coded fronts: none listed for {d:%B %-d}")
    return out


def wpc_chart(name):
    """WPC's day 3-7 front chart, published only as a picture: its valid date, issue time, front pixels by
    color, and highs and lows. Stops if the date printed on it can't be read."""
    import io, subprocess
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(get(f"https://www.wpc.ncep.noaa.gov/medr/{name}", name))).convert("RGB")
    if im.size != (848, 638):
        raise NoData(f"{name}: NOAA changed the picture's size")

    def read(y0, y1):
        c = im.convert("L").crop((20, y0, 285, y1)); c = c.resize((c.width * 6, c.height * 6), 3).filter(ImageFilter.GaussianBlur(2))
        pad = Image.new("L", (c.width + 80, c.height + 80), 255); pad.paste(c, (40, 40))
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            pad.save(f.name); return subprocess.run(["tesseract", f.name, "-", "--psm", "7"], capture_output=True, text=True).stdout
    txt = read(592, 604); m = re.search(r"12Z\s+([A-Z]{3})\s+([A-Z]{3})\s+(\d{1,2})\s+(\d{4})", txt)
    try:
        d = datetime.strptime(" ".join(m.groups()[1:]), "%b %d %Y").date(); assert d.strftime("%a").upper() == m.group(1)
    except Exception:
        raise NoData(f"{name}: couldn't read the valid date ({txt.strip()[:40]})")
    a = np.array(im); a[540:, 700:] = 255; a[560:, :300] = 255
    is_ = lambda c: (a == c).all(axis=2)
    mask = {"#9a5b13": is_((255, 130, 71)), "#7c3aed": is_((145, 44, 238)), "#d11f1f": is_((255, 0, 0)), "#1d4ed8": is_((0, 0, 255))}
    H = np.zeros((15, 14), bool); H[:, :4] = H[:, 10:] = H[5:9] = True
    L = np.zeros((15, 14), bool); L[:, :4] = L[12:] = True
    marks = []
    for ch, g, col in (("H", H, "#1d4ed8"), ("L", L, "#d11f1f")):
        k = mask[col]; win = np.lib.stride_tricks.sliding_window_view(k, g.shape)
        on, off = (win & g).sum((2, 3)) / g.sum(), (win & ~g).sum((2, 3)) / (~g).sum(); score = np.where((on > .78) & (off < .45), on - off, 0)
        while score.max() > 0:
            y, x = np.unravel_index(score.argmax(), score.shape); marks.append((ch, x + 6.5, y + 7.0)); k[y:y + 15, x:x + 14] &= ~g
            score[max(0, y - 10):y + 10, max(0, x - 10):x + 10] = 0
    return d, mask, marks


def chart_px_to_map(x, y):
    """Pixels on the WPC chart to our map. The chart's projection was fitted to its state borders (error under 1 pixel)."""
    from pyproj import Transformer
    from basemap import T
    back = Transformer.from_crs("+proj=stere +lat_0=90 +lat_ts=60 +lon_0=-103.007759 +R=6371200", "EPSG:4326", always_xy=True)
    lon, lat = back.transform((np.asarray(x) - 382.621613) / 1.02574479e-4, (-293.460946 - np.asarray(y)) / 1.02574479e-4)
    return T.transform(lon, lat)


def chart_ext(n, raised=False, lines=False):
    """Days 4-7: WPC's forecast fronts over the NWS chance of precipitation."""
    def run(o):
        from scipy.ndimage import binary_closing, gaussian_filter
        want = datetime.now(CT).date() + timedelta(days=n - 1); d = None
        for c in "jklmn":                                  # WPC days 3 to 7
            try:
                d, mask, marks = wpc_chart(f"9{c}hwbg_conus.gif")
            except NoData as e:
                err = e; continue
            if d == want:
                break
        if d != want:
            raise NoData(f"National forecast: no WPC chart for {want:%A, %B %-d} yet")
        if raised:
            m, cyc = tv_page(o, d, lines)
        else:
            gs = []
            for part in ("VP.001-003/", "VP.004-007/"):
                ll, out = read_grib(get(NDFD.replace("VP.001-003/", part) + "ds.pop12.bin", part[3:10] + "_pop12.bin")); gs += out
            if datetime.now(timezone.utc) - max(x[0] for x in gs) > timedelta(hours=18):
                raise NoData("Chance of precipitation: forecast is too old")
            gs = [x for x in gs if (x[1] - timedelta(hours=6)).astimezone(CT).date() == d]      # 12-hour periods centered on this day
            full = any((x[1] - timedelta(hours=6)).astimezone(CT).hour >= 9 for x in gs)         # includes the daytime half
            m = Map("National Forecast", f"{d:%A, %B %-d, %Y}", o.region, bool(FIX)); cols = ["#d9efd5", "#a6d8a4", "#5fb276", "#2b8459"]
            if full:
                pop = np.nanmax(np.stack([x[2] for x in gs]), axis=0)
                m.contour(*ll, np.where(np.isfinite(pop), np.clip(pop, 0, 100), 0), [30, 50, 70, 90, 101], cols)
        X, Y = chart_px_to_map(*np.meshgrid((np.arange(848 * 3) + .5) / 3 - .5, (np.arange(638 * 3) + .5) / 3 - .5))
        for i, (c, k) in enumerate(mask.items()):
            if k.any():
                k = k if i == 0 else k | binary_closing(k, np.ones((5, 5)))      # bridge 1-2 pixel gaps where other lines cross
                z = gaussian_filter(np.kron(k.astype(float), np.ones((3, 3))), 2.1)
                if raised:
                    import tv
                    tv.raised_shape(m, X, Y, z, c, i * .1)
                else:
                    m.ax.contourf(X, Y, z, levels=[.27, 2], colors=[c], zorder=10 + i * .1)
        for ch, x, y in marks:
            mx, my = chart_px_to_map(x, y)
            if m.ext[0] < mx < m.ext[2] and m.ext[1] < my < m.ext[3]:
                if raised:
                    tv.letter(m, ch, mx, my); continue
                m.ax.text(mx, my, ch, fontsize=30, weight="bold", ha="center", va="center", color="#1d4ed8" if ch == "H" else "#d11f1f", path_effects=m._halo(3.5), zorder=14)
        m.ax.set_xlim(m.ext[0], m.ext[2]); m.ax.set_ylim(m.ext[1], m.ext[3])
        if raised:
            return tv_save(m, o, cyc, lines)
        rain = [("90% or more", cols[3]), ("70–90%", cols[2]), ("50–70%", cols[1]), ("30–50%", cols[0])] if full else [("Not yet available", "#f1f4f7")]
        m.legend("Chance of precipitation", rain, o.note)
        m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center (fronts); National Weather Service (precipitation)", stamp(max(x[0] for x in gs)) if gs else None)
    return run


def chart(n, raised=False, lines=False):
    def run(o):
        svc = f"{V}/outlooks/natl_fcst_wx_chart/MapServer"
        for wait in (0, 20, 40):       # NOAA briefly lists no layers while it reloads this service
            time.sleep(wait)
            ls = {l["name"].strip().lower(): l["id"] for l in json.loads(get(svc + "?f=json", "chart.json")).get("layers", [])}
            if f"day {n} fronts" in ls:
                break
        names = ("Highs and Lows", "Fronts", "Rain/Thunderstorms", "Rain", "Mixed Precipitation", "Snow", "Severe Thunderstorms Possible", "Heavy Rain/Flash Flooding Possible", "Critical Fire Weather Possible", "Freezing Rain Possible", "Heavy Snow Possible")
        for nm in names:
            if f"day {n} {nm}".lower() not in ls:
                raise NoData(f"Forecast chart: layer 'day {n} {nm}' is missing from the NOAA service")
        # NOAA empties these layers for a few minutes while reloading them, which would draw a partly blank
        # map. So read until two readings in a row agree and fronts are present.
        last = None
        for attempt in range(3):
            got = {nm: layer(svc, ls[f"day {n} {nm}".lower()], f"chart{n}_" + re.sub(r"\W+", "_", nm.lower())) for nm in names}
            counts = [len(v) for v in got.values()]
            if got["Fronts"] and (counts == last or FIX):
                break
            last = counts; time.sleep(0 if FIX else 10)
        else:
            # fronts missing for a long time: take them from NOAA's coded file if the precipitation areas are there
            if counts != last or not any(got[k] for k in ("Rain", "Snow", "Mixed Precipitation", "Rain/Thunderstorms")):
                raise NoData(f"Forecast chart: day {n} is incomplete at NOAA right now")
            ds = [x for v in got.values() for f in v for x in re.findall(r"([A-Z][a-z]{2} \d{1,2} \d{4})", str(f["properties"].get("popupconte")))]
            if not ds:
                raise NoData(f"Forecast chart: day {n} has no valid date")
            cf = coded_fronts(datetime.strptime(ds[0], "%b %d %Y").date())
            mk = lambda g, feat: {"geometry": g, "properties": {"feat": feat, "popupconte": ds[0]}}
            got["Fronts"] = [mk({"type": "LineString", "coordinates": c}, k) for k, c in cf["fronts"]]
            got["Highs and Lows"] = [mk({"type": "Point", "coordinates": c}, w) for w, k in (("high", "H"), ("low", "L")) for c in cf[k]]
        t = fresh([f for v in got.values() for f in v if f["properties"].get("idp_filedate")], 30, "Forecast chart")
        # the chart states its own valid date, e.g. "Cold Front Valid: Fri Morning Dec 18 2026"
        ds = [x for f in got["Fronts"] + got["Highs and Lows"] for x in re.findall(r"([A-Z][a-z]{2} \d{1,2} \d{4})", str(f["properties"].get("popupconte")))]
        if not ds:
            raise NoData("Forecast chart: no valid date in the data")
        d = datetime.strptime(ds[0], "%b %d %Y")
        if d.date() < datetime.now(CT).date():
            raise NoData(f"Forecast chart: day {n} is for {d:%B %-d}, which has passed")
        if raised:
            import tv
            m, cyc = tv_page(o, d, lines)
            got.update({nm: [] for nm in names[2:]})           # the model precipitation replaces NOAA's outlined areas
        else:
            m = Map("National Forecast", d.strftime("%A, %B %-d, %Y"), o.region, bool(FIX))
        fills = [("Snow", "Snow", "#a9cdf0"), ("Mixed Precipitation", "Wintry mix", "#c3b1e1"), ("Rain", "Rain", "#bfe3bb"), ("Rain/Thunderstorms", "Rain and thunderstorms", "#57ab69")]   # later ones on top, as NOAA draws them
        hatch = [("Severe Thunderstorms Possible", "Severe storms possible", "#c77700"), ("Heavy Rain/Flash Flooding Possible", "Flash flooding possible", "#c01f1f"), ("Freezing Rain Possible", "Freezing rain possible", "#8e24aa"), ("Heavy Snow Possible", "Heavy snow possible", "#1d4ed8"), ("Critical Fire Weather Possible", "Critical fire weather possible", "#7a4b2a")]
        for k, _, c in fills:
            for f in got[k]: m.fill(f["geometry"], c, lw=0)
        for k, _, c in hatch:
            for f in got[k]: m.fill(f["geometry"], c, hatch="////", z=4)
        for f in got["Fronts"]:
            kind = str(f["properties"].get("feat", "")).lower().split()[0]; g = f["geometry"]
            for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
                m.front(line, kind, raised)
        for f in got["Highs and Lows"]:
            h = str(f["properties"].get("feat", "")).lower().startswith("high")
            if raised:
                from basemap import T
                x, y = T.transform(*f["geometry"]["coordinates"][:2])
                if m.ext[0] < x < m.ext[2] and m.ext[1] < y < m.ext[3]: tv.letter(m, "H" if h else "L", x, y)
                continue
            m.text(*f["geometry"]["coordinates"][:2], "H" if h else "L", fontsize=30, color="#1d4ed8" if h else "#d11f1f", weight="bold", zorder=14)
        if raised:
            return tv_save(m, o, cyc, lines)
        items = [(l, c) for k, l, c in fills if got[k]] + [(l, c, "hatch") for k, l, c in hatch if got[k]]
        if items or o.note:
            m.legend("Forecast", items, o.note)
        m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center", stamp(t))
    return run


# ------------------------------------------------------------------ custom maps drawn from a spec
def custom(o):
    """spec: title, subtitle, source (required); areas [{polygon:[[lon,lat],...], color, label, note, label_at}], states {KS: "#hex"}, legend [[label,color]], notes [..]"""
    s = json.load(open(o.spec))
    for k in ("title", "subtitle", "source"):
        if not s.get(k):
            raise SystemExit(f"spec needs '{k}'")
    m = Map(s["title"], s["subtitle"], o.region or s.get("region"), bool(FIX or s.get("sample")))
    from matplotlib.patches import PathPatch
    from basemap import geom_path
    for st, c in (s.get("states") or {}).items():
        if st in m.states: m.ax.add_patch(PathPatch(geom_path(m.states[st]), facecolor=c, edgecolor="none", zorder=2))
    for a in s.get("areas", []):
        g = shape({"type": "Polygon", "coordinates": [a["polygon"]]}); m.fill(g, a["color"], .55, edge=a["color"], lw=2)
        if a.get("note"): m.text(*(a.get("label_at") or g.representative_point().coords[0]), a["note"], color=INK)
    m.legend(s.get("legend_title", "Legend"), [tuple(x) for x in s.get("legend") or [(a["label"], a["color"]) for a in s.get("areas", [])]], o.note or s.get("notes", []))
    m.sites(o.site or [tuple(x) for x in s.get("sites", [])])
    m.save(o.out, s["source"] + ("; areas approximate" if s.get("areas") else ""), s.get("updated"))


# color scale of the National Weather Service's National Snowfall Forecast map
NWS_SNOW_L = [.1, 1, 2, 3, 4, 6, 8, 12, 18, 24, 30, 36, 60]
NWS_SNOW_C = ["#bdd7e7", "#6baed6", "#3182bd", "#08519c", "#082694", "#ffff96", "#ffc400", "#ff8700", "#db1400", "#9e0000", "#690000", "#360000"]
SNOW_L, SNOW_C = [.1, 1, 2, 4, 6, 8, 12, 18, 24, 60], ["#e6eef5", "#c5dcee", "#93bfe0", "#5c98cd", "#3470b3", "#24508f", "#5b3a94", "#8c3d99", "#c2578f"]
SEASON_L = [.1, 2, 6, 12, 24, 36, 60, 100, 150, 400]
ICE_L, ICE_C = [.01, .1, .25, .5, .75, 1, 3], ["#ead9f2", "#d0a9e0", "#b072c9", "#8e3fae", "#6a1f8a", "#430b5c"]
SWE_L, SWE_C = [.1, .5, 1, 2, 4, 8, 16, 32, 100], ["#e3f1f3", "#bfe0e6", "#8fc9d6", "#56a9c0", "#2f85a6", "#1f6389", "#24437a", "#3d2a66"]
MELT_L, MELT_C = [.01, .1, .25, .5, 1, 2, 10], ["#fdeccb", "#f8cf8a", "#f0a64f", "#e07a2f", "#b94a1e", "#7a2412"]
DEPTH_L = [.5, 2, 4, 8, 12, 20, 36, 60, 100, 400]
GUST_L, GUST_C = [25, 35, 45, 55, 65, 75, 100], ["#f6e7b8", "#efc66a", "#e39a3b", "#cf6427", "#a93226", "#6e1423"]
MAPS = {  # key: (section, title, function)
 "chart1": ("Forecast", "National forecast, today", chart(1)), "chart2": ("Forecast", "National forecast, tomorrow", chart(2)), "chart3": ("Forecast", "National forecast, day 3", chart(3)),
 "alerts": ("Hazards", "Active watches, warnings and advisories", alerts),
 "alert_severe": ("Hazards", "Severe storm watches, warnings and advisories", lambda o: alerts(o, ("Tornado / severe storm",), "Severe Storm Watches, Warnings and Advisories", True)),
 "alert_flood": ("Hazards", "Flood watches, warnings and advisories", lambda o: alerts(o, ("Flooding",), "Flood Watches, Warnings and Advisories", True)),
 "alert_snow": ("Hazards", "Winter weather watches, warnings and advisories", lambda o: alerts(o, ("Winter weather",), "Winter Weather Watches, Warnings and Advisories", True)),
 "alert_cold": ("Hazards", "Cold and freeze watches, warnings and advisories", lambda o: alerts(o, ("Cold",), "Cold and Freeze Watches, Warnings and Advisories", True)),
 "alert_heat": ("Hazards", "Heat watches, warnings and advisories", lambda o: alerts(o, ("Heat",), "Heat Watches, Warnings and Advisories", True)),
 "alert_wind": ("Hazards", "Wind watches, warnings and advisories", lambda o: alerts(o, ("Wind",), "Wind Watches, Warnings and Advisories", True)),
 "alert_fire": ("Hazards", "Fire weather watches, warnings and advisories", lambda o: alerts(o, ("Fire weather",), "Fire Weather Watches, Warnings and Advisories", True)),
 "alert_tropical": ("Hazards", "Tropical watches, warnings and advisories", lambda o: alerts(o, ("Tropical",), "Tropical Watches, Warnings and Advisories", True)),
 "alert_other": ("Hazards", "Fog, Air Quality and other watches, warnings and advisories", lambda o: alerts(o, ("Fog, air quality, other",), "Fog, Air Quality and Other Watches, Warnings and Advisories", True)),
 
 "gust3": ("Hazards", "Peak wind gusts", total("ds.wgust.bin", "Peak Wind Gusts", GUST_L, GUST_C, 2.23694, "miles per hour", "max")),
 **{f"qpf{n}": ("Rain", f"Rainfall total, day {n}", accum("rain", n)) for n in range(1, 8)},
 **{f"{k}{n}": ("Rain", f"{t}, {PERIODS[n][2].lower()}", rain_past(n, k == "raind")) for n in PERIODS for k, t in (("rainp", "Precipitation"), ("raind", "Precipitation departure"))},
 "snow3": ("Snow", "Snowfall forecast, next 3 days", total("ds.snow.bin", "Snowfall Forecast, Next 3 Days", NWS_SNOW_L, NWS_SNOW_C, 39.3701, "inches", "sum", ("{:.1f}", .1), nws=True)),
 "ice3": ("Snow", "Ice forecast", total("ds.iceaccum.bin", "Ice Accumulation Forecast", ICE_L, ICE_C, .0393701, "inches", "sum")), 
 "sf24": ("Snow", "24-hour snowfall", snowfall("24h")), "sf48": ("Snow", "48-hour snowfall", snowfall("48h")), "sf72": ("Snow", "72-hour snowfall", snowfall("72h")), "sf7d": ("Snow", "7-day snowfall", snowfall_week), "sfseason": ("Snow", "Season snowfall", snowfall("season")),
 "snowdep": ("Snow", "Season snowfall compared with normal", snow_departure), "depth": ("Snow", "Snow depth", snodas(1036, "Snow Depth", DEPTH_L, SNOW_C, .0393701, "inches", ("{:.0f}", .5))),
 "swe": ("Snow", "Snow water equivalent", snodas(1034, "Snow Water Equivalent", SWE_L, SWE_C, .0393701, "inches of water")), "melt": ("Snow", "Snow melt, past 24 hours", snodas(1044, "Snow Melt, Past 24 Hours", MELT_L, MELT_C, .000393701, "inches of water")),
 "wssi1": ("Winter", "Winter storm impacts, day 1", winter(1, "Winter Storm Impacts, Day 1", "wssi")), "wssi2": ("Winter", "Winter storm impacts, day 2", winter(2, "Winter Storm Impacts, Day 2", "wssi")),
 "wssi3": ("Winter", "Winter storm impacts, day 3", winter(3, "Winter Storm Impacts, Day 3", "wssi")), "winter": ("Winter", "Winter storm impacts, next 3 days", winter(4, "Winter Storm Impacts, Next 3 Days", "wssi")),
 "winter_alerts": ("Winter", "Winter watches, warnings and advisories", lambda o: alerts(o, ("Winter weather", "Cold"), "Winter Watches, Warnings and Advisories")),
 **{f"snowsum{n}": ("Snow", f"Snowfall total, day {n}", accum("snow", n)) for n in range(1, 8)},
 "drought": ("Drought", "U.S. Drought Monitor", drought), "drought_month": ("Drought", "Monthly drought outlook", drought_outlook(1, "Monthly Drought Outlook", 35, "dom")),
 "drought_season": ("Drought", "Seasonal drought outlook", drought_outlook(4, "Seasonal Drought Outlook", 35, "dos")),
 **{f"chart{n}": ("Forecast", f"National forecast, day {n}", chart_ext(n)) for n in (4, 5, 6, 7)},
 **{f"{k}{n}": ("Forecast", f"{t}, day {n}", (chart if n < 4 else chart_ext)(n, True, k == "tva")) for k, t in (("tv", "TV style"), ("tva", "TV style with pressure arrows")) for n in range(1, 8)},
 "now_slp": ("Now", "Current sea-level pressure", now_map("slp")), "now_dew": ("Now", "Current dew point", now_map("dew")),
 "now_temp": ("Temperature", "Current temperature", now_map("temp")), "now_feels": ("Winter", "Current feels-like temperature", now_map("feels")),
 **{f"{k}{n}": ("Temperature", f"{t}, day {n}", temps(k, n)) for k, t in (("high", "High temperature"), ("low", "Low temperature"), ("dep", "Temperature departure")) for n in range(1, 8)},
 "past7_dep": ("Temperature", "Temperature departure, past 7 days", past7("dep")), "past7_min": ("Temperature", "Lowest temperature, past 7 days", past7("min")),
 **{f"jet{w}{n}": ("Jet Stream", f"Jet stream, day {n}", jet(n, w == "na")) for n in range(1, 8) for w in ("", "na")},
 **{f"pattern{n}": ("Jet Stream", f"Jet stream pattern, day {n}", pattern(n)) for n in range(1, 13)},
 "rivers": ("Water", "River conditions now", rivers), "rivers_fcst": ("Water", "Highest river level forecast", lambda o: rivers(o, 15, "Highest River Level Forecast", "Peak category in the current National Weather Service river forecasts")),
 "t610": ("Extended", "6–10 day temperature", cpc("cpc_6_10_day_outlk", 0, 1, "6–10 Day Temperature Outlook", 48, "t610")), "p610": ("Extended", "6–10 day precipitation", cpc("cpc_6_10_day_outlk", 1, 0, "6–10 Day Precipitation Outlook", 48, "p610")),
 "t814": ("Extended", "8–14 day temperature", cpc("cpc_8_14_day_outlk", 0, 1, "8–14 Day Temperature Outlook", 48, "t814")), "p814": ("Extended", "8–14 day precipitation", cpc("cpc_8_14_day_outlk", 1, 0, "8–14 Day Precipitation Outlook", 48, "p814")),
 "t34": ("Extended", "Week 3–4 temperature", cpc("week34", "temp", 1, "Week 3–4 Temperature Outlook", 24 * 9, "t34")), "p34": ("Extended", "Week 3–4 precipitation", cpc("week34", "prcp", 0, "Week 3–4 Precipitation Outlook", 24 * 9, "p34")),
 "tmonth": ("Climate", "Monthly temperature", cpc("cpc_mthly_temp_outlk", 0, 1, "Monthly Temperature Outlook", 840, "tmonth")), "pmonth": ("Climate", "Monthly precipitation", cpc("cpc_mthly_precip_outlk", 0, 0, "Monthly Precipitation Outlook", 840, "pmonth")),
 "tseason": ("Climate", "Seasonal temperature", cpc("cpc_sea_temp_outlk", 0, 1, "Seasonal Temperature Outlook", 840, "tseason")), "pseason": ("Climate", "Seasonal precipitation", cpc("cpc_sea_precip_outlk", 0, 0, "Seasonal Precipitation Outlook", 840, "pseason")),
}

ALSO = {"wssi3": ["Snow"], "now_temp": ["Now"], "now_feels": ["Now"], "past7_min": ["Now"]}      # maps that appear under a second tab
SECTIONS = ["Now", "Forecast", "Extended", "Jet Stream", "Hazards", "Rain", "Snow", "Winter", "Temperature", "Drought", "Water", "Climate"]
MAPS = dict(sorted(MAPS.items(), key=lambda kv: SECTIONS.index(kv[1][0])))



def group(k):
    """Heading this map sits under on its tab, below the tab's other maps."""
    if k.startswith("rain"):
        return "Past precipitation and departure from normal"
    return "TV style with pressure arrows" if k.startswith("tva") else "TV style" if k.startswith("tv") else None


def source_name(k):
    """Short source line for the web page."""
    if k.startswith("now"):
        return "National Weather Service"
    if k.startswith("past7"):
        return "NOAA Regional Climate Centers"
    if k.startswith("pattern"):
        return "NOAA Global Ensemble Forecast System"
    if k.startswith("snowsum"):
        return "NOAA National Blend of Models"
    if k.startswith("qpf"):
        return "NOAA Weather Prediction Center"
    if k.startswith("rain"):
        return "NOAA National Weather Service"
    if k.startswith("tv"):
        return "NOAA Weather Prediction Center, NOAA Global Forecast System"
    if k.startswith("jet"):
        return "NOAA Global Forecast System"
    if re.match(r"(high|low|dep)\d", k):
        return "National Weather Service" + (", NOAA normals" if k[0] == "d" else "")
    for name, keys in (("National Weather Service", "alerts winter_alerts gust3 snow3 ice3 " + " ".join(k for k in MAPS if k.startswith("alert_"))), ("U.S. Drought Monitor", "drought"), ("NOAA National Water Prediction Service", "rivers rivers_fcst"),
                       ("NOAA NOHRSC", "sf24 sf48 sf72 sf7d sfseason depth swe melt"), ("NOAA Regional Climate Centers", "snowdep"), ("NOAA Weather Prediction Center", "chart1 chart2 chart3 chart4 chart5 chart6 chart7 qpf1 qpf3 qpf7 winter wssi1 wssi2 wssi3")):
        if k in keys.split():
            return name
    return "NOAA Climate Prediction Center"


def site(s):
    try:
        n, a, b = s.rsplit(",", 2); a, b = float(a), float(b); assert 24 < a < 50 and -126 < b < -66; return n.strip(), a, b
    except Exception:
        raise argparse.ArgumentTypeError('use "Name,latitude,longitude" inside the lower 48')


def draw_job(job):
    keys, folder, built = job; out = []
    for k in keys:
        # the past-7-days maps change once a day and the request is slow: reuse today's, once drawn after 10 AM
        if k.startswith("past7") and OLD and (e := OLD.get("maps", {}).get(k)) and e.get("ok") and e.get("updated"):
            t = datetime.fromisoformat(e["updated"]).astimezone(CT); src = os.path.join(OLD["dir"], k + ".png")
            if t.date() == datetime.now(CT).date() and t.hour >= 10 and os.path.exists(src):
                import shutil
                shutil.copy(src, os.path.join(folder, k + ".png")); out.append((k, {**e, "section": MAPS[k][0], "also": ALSO.get(k, [])})); print("SAME", k, flush=True); continue
        sec, title, fn = MAPS[k]; r = {"section": sec, "title": title, "source": source_name(k), "also": ALSO.get(k, []), "ok": True, **({"group": group(k)} if group(k) else {})}
        o = argparse.Namespace(out=os.path.join(folder, k + ".png"), region=None, site=[], note=[]); t0 = time.time()
        try:
            fn(o); r["updated"] = built; r["title"] = getattr(o, "title", title)
        except Skip:
            print("SKIP", k); continue
        except Exception as e:
            r.update(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        print("OK  " if r["ok"] else "FAIL", k, r.get("error", ""), f"({time.time() - t0:.0f}s)", flush=True); out.append((k, r))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map"); ap.add_argument("-o", "--out", default="map.png"); ap.add_argument("--region"); ap.add_argument("--site", action="append", type=site, default=[])
    ap.add_argument("--note", action="append", default=[]); ap.add_argument("--spec"); ap.add_argument("--only", help="with all: draw only keys starting with this")
    o = ap.parse_args()
    if o.map == "list":
        for k, (s, t, _) in MAPS.items(): print(f"{k:15} {s:28} {t}")
        return 0
    if o.map == "custom":
        custom(o); print("saved", o.out); return 0
    if o.map != "all":
        if o.map not in MAPS: raise SystemExit(f"Unknown map '{o.map}'. Run: bwo_map.py list")
        try:
            MAPS[o.map][2](o)
        except Skip:
            print("NOT DRAWN: that day is past the end of the forecast", file=sys.stderr); return 2
        except NoData as e:
            print(f"NOT DRAWN: {e}", file=sys.stderr); return 2
        print("saved", o.out); return 0
    os.makedirs(o.out, exist_ok=True); folder = o.out; st = {"built": datetime.now(timezone.utc).isoformat(), "maps": {}}
    # draw several at once; maps that share large downloads stay together
    groups = [[f"pattern{n}" for n in range(1, 13)], [f"qpf{n}" for n in range(1, 8)], [f"snowsum{n}" for n in range(1, 8)], ["depth", "swe", "melt"], [k for k in MAPS if k.startswith(("alert", "winter_alerts"))]] + [[f"jet{n}", f"jetna{n}"] for n in range(1, 8)] + [[f"tv{n}", f"tva{n}"] for n in range(1, 8)] + [[f"{k}{n}" for n in PERIODS for k in ("rainp", "raind")]] + [[f"{k}{n}" for n in range(1, 8)] for k in ("high", "low", "dep")]
    jobs = groups + [[k] for k in MAPS if not any(k in g for g in groups)]
    if o.only:
        jobs = [[k] for k in MAPS if k.startswith(o.only)]; st["only"] = o.only
    st["order"] = list(MAPS)
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = dict(x for part in ex.map(draw_job, [(j, folder, st["built"]) for j in jobs]) for x in part)
    st["maps"] = {k: res[k] for k in MAPS if k in res}
    json.dump(st, open(os.path.join(folder, "status.json"), "w"), indent=1)
    return 0 if all(r["ok"] for r in st["maps"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
