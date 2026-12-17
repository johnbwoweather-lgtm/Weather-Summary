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


def get(url, key=None):
    if FIX:
        p = os.path.join(FIX, key)
        if not os.path.exists(p):
            raise NoData(f"no test file {key}")
        return open(p, "rb").read()
    err = None
    for n in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "BlueWaterOutlook-maps (john.bwoweather@gmail.com)"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            err = e
        if n < 2:
            time.sleep(6 * (n + 1))
    raise NoData(f"{urllib.parse.urlparse(url).netloc} did not answer: {err}")


def layer(service, lid, key):
    """All features of one NOAA map layer, with lower-case field names."""
    feats, off = [], 0
    while True:
        u = f"{service}/{lid}/query?where=1%3D1&outFields=*{BBOX}&outSR=4326&f=geojson&maxAllowableOffset=0.01&orderByFields=objectid&resultOffset={off}&resultRecordCount=1000"
        j = json.loads(get(u, key + ".json"))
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


def cpc(svc, lid, temp, title, hours, key):
    def run(o):
        fs = layer(f"{V}/outlooks/{svc}/MapServer", lid, key); t = fresh(fs, hours, title)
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


def qpf(lid, title, key):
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
    import eccodes as ec
    with tempfile.NamedTemporaryFile(delete=False) as tf:
        tf.write(get(NDFD + name, name))
    out, ll = [], None
    with open(tf.name, "rb") as fh:
        while (g := ec.codes_grib_new_from_file(fh)) is not None:
            I = lambda k: ec.codes_get(g, k, int)
            nx, ny = I("Nx"), I("Ny"); k = max(1, nx // 700)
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
        raise NoData(f"{name}: empty file")
    age = (datetime.now(timezone.utc) - max(r for r, _, _ in out)).total_seconds() / 3600
    if age > 18:
        raise NoData(f"{name}: forecast is {age:.0f} hours old")
    return ll, sorted(out, key=lambda r: r[1])


TEMP_C = ["#3b1a6e", "#5a3a9c", "#6f6bc4", "#4c7fc9", "#5aa3dc", "#8cc7ea", "#bfe2f3", "#d6ecd9", "#b5dba0", "#f7ea9c", "#f9cf6b", "#f3a64a", "#e57436", "#cc4427", "#9c1f1c", "#66101a"]


def temps(name, n, what):
    def run(o):
        (lon, lat), gs = grids(name)
        now = datetime.now(timezone.utc); gs = [g for g in gs if g[1] > now + timedelta(hours=2)]
        if len(gs) <= n:
            raise NoData(f"{what}: that day isn't in the file")
        run_t, end, k = gs[n]; v = k * 9 / 5 - 459.67
        if not -90 < np.nanmin(v) <= np.nanmax(v) < 145:
            raise NoData(f"{what}: values out of range ({np.nanmin(v):.0f} to {np.nanmax(v):.0f} °F)")
        d = (end - timedelta(hours=8)).astimezone(CT) if "max" in name else end.astimezone(CT)
        m = Map(what, d.strftime("%A, %B %-d, %Y"), o.region, bool(FIX))
        lv = list(range(-40, 121, 10)); m.contour(lon, lat, np.clip(v, -39.9, 119.9), lv, TEMP_C)
        # spot values at cities
        from basemap import CITIES, T
        done = []
        for c, la, lo in CITIES:
            x, y = T.transform(lo, la); w = m.ext[2] - m.ext[0]
            if any(abs(x - a) < w * .05 and abs(y - b) < w * .045 for a, b in done) or not m.land.buffer(10000).contains(shape({"type": "Point", "coordinates": (x, y)})):
                continue
            i = np.unravel_index(np.nanargmin((lat - la) ** 2 + ((lon - lo) * np.cos(np.radians(la))) ** 2), lat.shape)
            if np.isfinite(v[i]) and abs(lat[i] - la) < .1 and abs(lon[i] - lo) < .15 * (1 if not FIX else 3):
                done.append((x, y)); m.text(lo, la, f"{v[i]:.0f}", fontsize=13, va="top" if m.region else "center")
        lo_, hi_ = np.nanmin(v), np.nanmax(v)
        m.legend("Temperature (°F)", [(f"{a} to {a + 10}", c) for a, c in zip(lv, TEMP_C) if a + 10 > lo_ and a < hi_][::-1], o.note)
        m.sites(o.site); m.save(o.out, "National Weather Service gridded forecast (NDFD)", stamp(run_t))
    return run


def total(name, what, levels, colors, scale, unit, how):
    def run(o):
        (lon, lat), gs = grids(name); now = datetime.now(timezone.utc)
        gs = [g for g in gs if now < g[1] <= now + timedelta(hours=72)]
        if not gs:
            raise NoData(f"{what}: no current forecast periods")
        if gs[-1][1] < now + timedelta(hours=48):
            raise NoData(f"{what}: the file only reaches {stamp(gs[-1][1])}")
        v = (np.nansum if how == "sum" else np.nanmax)(np.stack([g[2] for g in gs]), axis=0) * scale
        if np.nanmax(v) > levels[-1] * 3:
            raise NoData(f"{what}: values look wrong (max {np.nanmax(v):.0f} {unit})")
        m = Map(what, f"Through {stamp(gs[-1][1])}", o.region, bool(FIX))
        m.contour(lon, lat, np.where(np.isfinite(v), np.minimum(v, levels[-1] * .999), 0), levels, colors)
        items = [(f"{levels[i]:g} – {levels[i + 1]:g}" if i + 2 < len(levels) else f"{levels[i]:g}+", c) for i, c in enumerate(colors)]
        m.legend(unit[0].upper() + unit[1:], items[::-1], o.note)
        m.sites(o.site); m.save(o.out, "National Weather Service gridded forecast (NDFD)", stamp(max(g[0] for g in gs)))
    return run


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


def rivers(o):
    fs = layer(f"{EV}/water/riv_gauges/MapServer", 0, "rivers"); t = fresh(fs, 6, "River gauges")
    lv = [("low_threshold", "Low water", "#8a5a1f", 6), ("action", "Near flood (action stage)", "#f5c518", 7), ("minor", "Minor flooding", "#f28c28", 9), ("moderate", "Moderate flooding", "#dc2626", 10), ("major", "Major flooding", "#9333ea", 12)]
    m = Map("River Conditions", "Observed river levels at National Weather Service gauges", o.region, bool(FIX)); n = {}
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


def alerts(o):
    fs = layer(f"{EV}/WWA/watch_warn_adv/MapServer", 1, "alerts")
    if not fs:
        raise NoData("NWS alerts: the service returned no alerts, which can't be trusted; try again in a few minutes")
    fs = [f for f in fs if not re.search(r"marine|gale|small craft|seas|rip current|surf|freezing spray|lakeshore|coastal|statement|outlook", f["properties"].get("prod_type") or "", re.I)]
    rank = {"advisory": (.38, 3), "watch": (.6, 3.3), "warning": (1, 3.6)}; used = {}
    m = Map("Active Watches, Warnings and Advisories", f"In effect {stamp(datetime.now(timezone.utc))}", o.region, bool(FIX))
    for f in fs:
        p = f["properties"]["prod_type"]; lvl = next((k for k in rank if k in p.lower()), "advisory")
        nm, _, c = next(h for h in HAZ if re.search(h[1], p, re.I)); g = m.fill(f["geometry"], c, rank[lvl][0], lw=.15, z=rank[lvl][1])
        if g.intersects(m.land):
            used[nm] = c
    items = [(nm, c) for nm, _, c in HAZ if nm in used] or [("None in this area", "#f1f4f7")]
    m.legend("Hazard", items + [("Shade", None, "group"), ("Warning", "#4a5563"), ("Watch", "#929aa3"), ("Advisory", "#bbc0c6")], o.note); m.sites(o.site)
    m.save(o.out, "National Weather Service", stamp(datetime.now(timezone.utc)))


def winter(o):
    fs = layer(f"{V}/outlooks/wpc_wssi/MapServer", 4, "wssi"); t = fresh(fs, 30, "Winter storm impacts")
    c = {"WINTER WEATHER AREA": ("Winter weather area", "#dbe6ee"), "MINOR": ("Minor impacts", "#f7e58b"), "MODERATE": ("Moderate impacts", "#f0973a"), "MAJOR": ("Major impacts", "#d42f35"), "EXTREME": ("Extreme impacts", "#6d479c")}
    m = Map("Winter Storm Impacts", "Expected impact over the next 3 days", o.region, bool(FIX))
    for f in sorted(fs, key=lambda f: list(c).index(str(f["properties"]["impact"]).upper()) if str(f["properties"]["impact"]).upper() in c else -1):
        k = str(f["properties"]["impact"]).upper()
        if k in c:
            m.fill(f["geometry"], c[k][1], lw=.2)
    m.legend("Impact level", list(c.values())[::-1], o.note); m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center (WSSI)", stamp(t))


def chart(n):
    def run(o):
        svc = f"{V}/outlooks/natl_fcst_wx_chart/MapServer"
        ls = {l["name"].strip().lower(): l["id"] for l in json.loads(get(svc + "?f=json", "chart.json")).get("layers", [])}
        got = {}
        for nm in ("Highs and Lows", "Fronts", "Rain/Thunderstorms", "Rain", "Mixed Precipitation", "Snow", "Severe Thunderstorms Possible", "Heavy Rain/Flash Flooding Possible", "Critical Fire Weather Possible", "Freezing Rain Possible", "Heavy Snow Possible"):
            k = f"day {n} {nm}".lower()
            if k not in ls:
                raise NoData(f"Forecast chart: layer '{k}' is missing from the NOAA service")
            got[nm] = layer(svc, ls[k], f"chart{n}_" + re.sub(r"\W+", "_", nm.lower()))
        t = fresh([f for v in got.values() for f in v], 30, "Forecast chart")
        d = datetime.now(CT) + timedelta(days=n - 1)
        m = Map("National Forecast", d.strftime("%A, %B %-d, %Y") + "  ·  Fronts, pressure and precipitation", o.region, bool(FIX))
        fills = [("Snow", "Snow", "#a9cdf0"), ("Mixed Precipitation", "Wintry mix", "#c3b1e1"), ("Rain", "Rain", "#bfe3bb"), ("Rain/Thunderstorms", "Rain and thunderstorms", "#57ab69")]   # later ones on top, as NOAA draws them
        hatch = [("Severe Thunderstorms Possible", "Severe storms possible", "#c77700"), ("Heavy Rain/Flash Flooding Possible", "Flash flooding possible", "#c01f1f"), ("Freezing Rain Possible", "Freezing rain possible", "#8e24aa"), ("Heavy Snow Possible", "Heavy snow possible", "#1d4ed8"), ("Critical Fire Weather Possible", "Critical fire weather possible", "#7a4b2a")]
        for k, _, c in fills:
            for f in got[k]: m.fill(f["geometry"], c, lw=0)
        for k, _, c in hatch:
            for f in got[k]: m.fill(f["geometry"], c, hatch="////", z=4)
        for f in got["Fronts"]:
            kind = str(f["properties"].get("feat", "")).lower().split()[0]; g = f["geometry"]
            for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
                m.front(line, kind)
        for f in got["Highs and Lows"]:
            h = str(f["properties"].get("feat", "")).lower().startswith("high")
            m.text(*f["geometry"]["coordinates"][:2], "H" if h else "L", fontsize=30, color="#1d4ed8" if h else "#d11f1f", weight="bold", zorder=14)
        items = [(l, c) for k, l, c in fills if got[k]] + [(l, c, "hatch") for k, l, c in hatch if got[k]]
        items += [("Cold front", "#1d4ed8", "line"), ("Warm front", "#d11f1f", "line"), ("Occluded front", "#7c3aed", "line"), ("Trough", "#9a5b13", "dash")]
        m.legend("Forecast", items, o.note); m.sites(o.site); m.save(o.out, "NOAA Weather Prediction Center", stamp(t))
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


SNOW_L, SNOW_C = [.1, 1, 2, 4, 6, 8, 12, 18, 24, 60], ["#e6eef5", "#c5dcee", "#93bfe0", "#5c98cd", "#3470b3", "#24508f", "#5b3a94", "#8c3d99", "#c2578f"]
GUST_L, GUST_C = [25, 35, 45, 55, 65, 75, 100], ["#f6e7b8", "#efc66a", "#e39a3b", "#cf6427", "#a93226", "#6e1423"]
MAPS = {  # key: (section, title, function)
 "chart1": ("Hazards", "National forecast, today", chart(1)), "chart2": ("Hazards", "National forecast, tomorrow", chart(2)), "chart3": ("Hazards", "National forecast, day 3", chart(3)),
 "alerts": ("Hazards", "Active watches, warnings and advisories", alerts), "winter": ("Hazards", "Winter storm impacts, next 3 days", winter),
 "gust3": ("Hazards", "Peak wind gusts, next 3 days", total("ds.wgust.bin", "Peak Wind Gusts, Next 3 Days", GUST_L, GUST_C, 2.23694, "miles per hour", "max")),
 "qpf1": ("Rain, snow and temperature", "Rainfall forecast, day 1", qpf(1, "Rainfall Forecast, Day 1", "qpf1")), "qpf3": ("Rain, snow and temperature", "Rainfall forecast, 3 days", qpf(9, "Rainfall Forecast, Next 3 Days", "qpf3")),
 "qpf7": ("Rain, snow and temperature", "Rainfall forecast, 7 days", qpf(11, "Rainfall Forecast, Next 7 Days", "qpf7")),
 "snow3": ("Rain, snow and temperature", "Snowfall forecast, 3 days", total("ds.snow.bin", "Snowfall Forecast, Next 3 Days", SNOW_L, SNOW_C, 39.3701, "inches", "sum")),
 "high1": ("Rain, snow and temperature", "Next high temperatures", temps("ds.maxt.bin", 0, "Forecast High Temperatures")), "low1": ("Rain, snow and temperature", "Next low temperatures", temps("ds.mint.bin", 0, "Forecast Low Temperatures")),
 "drought": ("Drought and water", "U.S. Drought Monitor", drought), "drought_month": ("Drought and water", "Monthly drought outlook", drought_outlook(1, "Monthly Drought Outlook", 35, "dom")),
 "drought_season": ("Drought and water", "Seasonal drought outlook", drought_outlook(4, "Seasonal Drought Outlook", 35, "dos")), "rivers": ("Drought and water", "River conditions", rivers),
 "t610": ("Climate outlooks", "6–10 day temperature", cpc("cpc_6_10_day_outlk", 0, 1, "6–10 Day Temperature Outlook", 48, "t610")), "p610": ("Climate outlooks", "6–10 day precipitation", cpc("cpc_6_10_day_outlk", 1, 0, "6–10 Day Precipitation Outlook", 48, "p610")),
 "t814": ("Climate outlooks", "8–14 day temperature", cpc("cpc_8_14_day_outlk", 0, 1, "8–14 Day Temperature Outlook", 48, "t814")), "p814": ("Climate outlooks", "8–14 day precipitation", cpc("cpc_8_14_day_outlk", 1, 0, "8–14 Day Precipitation Outlook", 48, "p814")),
 "tmonth": ("Climate outlooks", "Monthly temperature", cpc("cpc_mthly_temp_outlk", 0, 1, "Monthly Temperature Outlook", 840, "tmonth")), "pmonth": ("Climate outlooks", "Monthly precipitation", cpc("cpc_mthly_precip_outlk", 0, 0, "Monthly Precipitation Outlook", 840, "pmonth")),
 "tseason": ("Climate outlooks", "Seasonal temperature", cpc("cpc_sea_temp_outlk", 0, 1, "Seasonal Temperature Outlook", 840, "tseason")), "pseason": ("Climate outlooks", "Seasonal precipitation", cpc("cpc_sea_precip_outlk", 0, 0, "Seasonal Precipitation Outlook", 840, "pseason")),
}


def site(s):
    try:
        n, a, b = s.rsplit(",", 2); a, b = float(a), float(b); assert 24 < a < 50 and -126 < b < -66; return n.strip(), a, b
    except Exception:
        raise argparse.ArgumentTypeError('use "Name,latitude,longitude" inside the lower 48')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map"); ap.add_argument("-o", "--out", default="map.png"); ap.add_argument("--region"); ap.add_argument("--site", action="append", type=site, default=[])
    ap.add_argument("--note", action="append", default=[]); ap.add_argument("--spec")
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
        except NoData as e:
            print(f"NOT DRAWN: {e}", file=sys.stderr); return 2
        print("saved", o.out); return 0
    os.makedirs(o.out, exist_ok=True); folder = o.out; st = {"built": datetime.now(timezone.utc).isoformat(), "maps": {}}
    for k, (s, t, fn) in MAPS.items():
        o.out = os.path.join(folder, k + ".png"); r = {"section": s, "title": t, "ok": True}
        try:
            fn(o); r["updated"] = st["built"]
        except Exception as e:
            r.update(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        st["maps"][k] = r; print("OK  " if r["ok"] else "FAIL", k, r.get("error", ""), flush=True)
    json.dump(st, open(os.path.join(folder, "status.json"), "w"), indent=1)
    return 0 if all(r["ok"] for r in st["maps"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
