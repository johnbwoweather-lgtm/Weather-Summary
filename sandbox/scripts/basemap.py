"""Base map for Blue Water Outlook maps: states, counties, projection, page layout."""
import json, os, textwrap
from datetime import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, patheffects as pe
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Rectangle
from pyproj import Transformer
from shapely.geometry import shape, box, Point
from shapely.ops import unary_union
from logo import draw_logo

HERE = os.path.dirname(os.path.abspath(__file__))
for f in font_manager.findSystemFonts():
    if "Inter" in os.path.basename(f):
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]

NAVY, TEAL, INK, MUTED = "#0d4280", "#009fbf", "#1f2d3d", "#5a6b80"
LAND, LINE, RULE = "#f1f4f7", "#8795a6", "#d6dee8"
T = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
NA_CRS = "+proj=laea +lat_0=44 +lon_0=-100 +R=6371200"      # North America view
T_NA = Transformer.from_crs("EPSG:4326", NA_CRS, always_xy=True)
NA_LAND = "840 124 484 304 192 214 332 388 630 044 084 320 340 222 558 188 591 170 862".split()
FIPS = {"01":"AL","04":"AZ","05":"AR","06":"CA","08":"CO","09":"CT","10":"DE","11":"DC","12":"FL","13":"GA","16":"ID","17":"IL","18":"IN",
 "19":"IA","20":"KS","21":"KY","22":"LA","23":"ME","24":"MD","25":"MA","26":"MI","27":"MN","28":"MS","29":"MO","30":"MT","31":"NE","32":"NV",
 "33":"NH","34":"NJ","35":"NM","36":"NY","37":"NC","38":"ND","39":"OH","40":"OK","41":"OR","42":"PA","44":"RI","45":"SC","46":"SD","47":"TN",
 "48":"TX","49":"UT","50":"VT","51":"VA","53":"WA","54":"WV","55":"WI","56":"WY"}
REGIONS = {"northwest":"WA OR ID MT","southwest":"CA NV AZ UT NM CO","northern plains":"MT ND SD NE WY","southern plains":"TX OK KS NM AR LA",
 "central plains":"KS NE CO MO IA OK","midwest":"MN WI MI IA IL IN OH MO","great lakes":"MN WI MI IL IN OH NY PA","southeast":"FL GA AL MS SC NC TN LA",
 "mid-atlantic":"VA WV MD DE PA NJ DC NC","northeast":"ME NH VT MA CT RI NY PA NJ"}
CITIES = [("Seattle",47.61,-122.33),("Spokane",47.66,-117.43),("Portland",45.52,-122.68),("Boise",43.62,-116.2),("Sacramento",38.58,-121.49),
 ("San Francisco",37.77,-122.42),("Los Angeles",34.05,-118.24),("San Diego",32.72,-117.16),("Las Vegas",36.17,-115.14),("Reno",39.53,-119.81),("Phoenix",33.45,-112.07),
 ("Salt Lake City",40.76,-111.89),("Albuquerque",35.08,-106.65),("Denver",39.74,-104.99),("Billings",45.78,-108.5),("Missoula",46.87,-113.99),("Cheyenne",41.14,-104.82),
 ("Bismarck",46.81,-100.78),("Fargo",46.88,-96.79),("Rapid City",44.08,-103.23),("Sioux Falls",43.55,-96.73),("Omaha",41.26,-95.94),("North Platte",41.12,-100.77),
 ("Kansas City",39.1,-94.58),("Wichita",37.69,-97.33),("Manhattan",39.18,-96.57),("Dodge City",37.75,-100.02),("Goodland",39.35,-101.71),("Oklahoma City",35.47,-97.52),("Tulsa",36.15,-95.99),
 ("Amarillo",35.22,-101.83),("Lubbock",33.58,-101.86),("Midland",32.0,-102.08),("El Paso",31.76,-106.49),("Dallas",32.78,-96.8),("Austin",30.27,-97.74),("San Antonio",29.42,-98.49),
 ("Houston",29.76,-95.37),("Laredo",27.51,-99.51),("Corpus Christi",27.8,-97.4),("Brownsville",25.9,-97.5),("New Orleans",29.95,-90.07),("Shreveport",32.53,-93.75),("Little Rock",34.75,-92.29),
 ("Memphis",35.15,-90.05),("Nashville",36.16,-86.78),("Jackson",32.3,-90.18),("Birmingham",33.52,-86.8),("Mobile",30.69,-88.04),("Atlanta",33.75,-84.39),("Savannah",32.08,-81.09),
 ("Jacksonville",30.33,-81.66),("Orlando",28.54,-81.38),("Tampa",27.95,-82.46),("Miami",25.76,-80.19),("Charleston",32.78,-79.93),("Charlotte",35.23,-80.84),("Raleigh",35.78,-78.64),
 ("Richmond",37.54,-77.44),("Washington",38.91,-77.04),("Philadelphia",39.95,-75.17),("Pittsburgh",40.44,-80.0),("New York",40.71,-74.01),("Albany",42.65,-73.75),("Buffalo",42.89,-78.88),
 ("Boston",42.36,-71.06),("Burlington",44.48,-73.21),("Portland",43.66,-70.26),("Cleveland",41.5,-81.69),("Columbus",39.96,-83.0),("Cincinnati",39.1,-84.51),("Detroit",42.33,-83.05),
 ("Grand Rapids",42.96,-85.66),("Indianapolis",39.77,-86.16),("Louisville",38.25,-85.76),("Chicago",41.88,-87.63),("Springfield",39.78,-89.65),("St. Louis",38.63,-90.2),("Milwaukee",43.04,-87.91),
 ("Green Bay",44.51,-88.01),("Minneapolis",44.98,-93.27),("Duluth",46.79,-92.1),("Des Moines",41.59,-93.62)]


def _topo(name, file="counties-10m.json", keep=None):
    t = json.load(open(os.path.join(HERE, "data", file)))
    (sx, sy), (tx, ty) = t["transform"]["scale"], t["transform"]["translate"]
    arcs = []
    for a in t["arcs"]:
        c = np.cumsum(np.array(a, float), axis=0)
        arcs.append(np.column_stack([c[:, 0] * sx + tx, c[:, 1] * sy + ty]).tolist())

    def ring(ids):
        out = []
        for i in ids:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += pts if not out else pts[1:]
        return out
    for g in t["objects"][name]["geometries"]:
        fid = str(g.get("id", "")).zfill(2)
        if (fid not in keep if keep else fid[:2] not in FIPS) or not g.get("arcs"):
            continue
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        rings = [[r for r in map(ring, p) if len(r) >= 4] for p in polys]
        yield fid, shape({"type": "MultiPolygon", "coordinates": [p for p in rings if p]}).buffer(0)


def project(geom, tr=T):
    from shapely.ops import transform
    return transform(lambda x, y, z=None: tr.transform(x, y), geom)


def geom_path(geom):
    verts, codes = [], []
    for p in getattr(geom, "geoms", [geom]):
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        for r in [p.exterior, *p.interiors]:
            c = np.asarray(r.coords)[:, :2]
            verts.append(c); codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return Path(np.vstack(verts), codes) if verts else None


class Map:
    """One 16:9 page. Draw data with fill()/contour()/points(), then legend() and save()."""

    def __init__(self, title, subtitle, region=None, sample=False, na=False, wide=False):
        self.fig = plt.figure(figsize=(16, 9), facecolor="white")
        self.region = None
        tr = T_NA if na else T
        states = {FIPS[f]: project(g, tr) for f, g in _topo("states")}
        if na:
            region = None; lands = [project(g, tr) for _, g in _topo("countries", "countries-50m.json", NA_LAND)]
        if region:
            codes = REGIONS.get(region.lower(), region.upper().replace(",", " ")).split()
            bad = [c for c in codes if c not in states]
            if bad:
                raise SystemExit(f"Unknown region or state: {' '.join(bad)}. Use state codes (KS or 'KS OK') or one of: {', '.join(REGIONS)}")
            self.region = codes
        show = {k: v for k, v in states.items() if not self.region or k in self.region}
        self.states, self.land = show, unary_union(lands if na else list(show.values()))
        # page furniture
        f = self.fig
        f.patches.append(Rectangle((0, 0.985), 1, 0.015, transform=f.transFigure, facecolor=NAVY))
        f.patches.append(Rectangle((0, 0.985), 0.16, 0.015, transform=f.transFigure, facecolor=TEAL))
        f.text(0.03, 0.945, title, fontsize=30, weight="bold", color=NAVY, va="top")
        f.text(0.03, 0.882, subtitle, fontsize=15.5, color=MUTED, va="top")
        draw_logo(f, [0.755, 0.895, 0.215, 0.05])
        f.patches.append(Rectangle((0.03, 0.838), 0.94, 0.0015, transform=f.transFigure, facecolor=RULE))
        # map frame, keeping true proportions
        ax = self.ax = f.add_axes([0.03 if wide else 0.025, 0.075, 0.94 if wide else 0.735, 0.75]); ax.axis("off")
        x0, y0, x1, y1 = self.land.bounds
        pad = 0.03 * max(x1 - x0, y1 - y0)
        x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
        want = ((0.94 if wide else 0.735) * 16) / (0.75 * 9); have = (x1 - x0) / (y1 - y0)
        if have < want:
            d = ((y1 - y0) * want - (x1 - x0)) / 2; x0 -= d; x1 += d
        else:
            d = ((x1 - x0) / want - (y1 - y0)) / 2; y0 -= d; y1 += d
        if na:
            half = 6.9e6 if wide else 5.4e6; x0, x1, y0, y1 = -half, half, -3.35e6, -3.35e6 + 2 * half / want
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); self.ext = (x0, y0, x1, y1)
        self.clip = PathPatch(geom_path(self.land), transform=ax.transData, facecolor=LAND, edgecolor="none", zorder=1)
        ax.add_patch(self.clip)
        if self.region and len(self.region) <= 8:
            want_ids = {k for k, v in FIPS.items() if v in self.region}
            for fid, g in _topo("counties"):
                if fid[:2] in want_ids:
                    ax.add_patch(PathPatch(geom_path(project(g)), facecolor="none", edgecolor="#aab6c3", lw=0.35, zorder=5))
        for g in show.values():
            ax.add_patch(PathPatch(geom_path(g), facecolor="none", edgecolor="#4c5b6c", lw=0.55 if na else 0.8, zorder=6))
        if na:
            for g in lands:
                ax.add_patch(PathPatch(geom_path(g), facecolor="none", edgecolor="#4c5b6c", lw=0.9, zorder=6))
        if self.region:
            self._cities()
        if sample:
            f.text(0.39, 0.45, "SAMPLE DATA – NOT A FORECAST", fontsize=34, weight="bold", color="#b91c1c", alpha=0.33, ha="center", va="center", rotation=18, zorder=50)

    def _halo(self, w=3):
        return [pe.withStroke(linewidth=w, foreground="white")]

    def _cities(self):
        placed = []
        span = self.ext[2] - self.ext[0]
        for name, lat, lon in CITIES:
            x, y = T.transform(lon, lat)
            if not self.land.contains(Point(x, y)) or any(abs(x - a) < span * .085 and abs(y - b) < span * .03 for a, b in placed):
                continue
            placed.append((x, y))
            self.ax.plot(x, y, "o", ms=4, color=INK, mec="white", mew=.8, zorder=8)
            self.ax.annotate(name, (x, y), xytext=(5, 3), textcoords="offset points", fontsize=10.5, color=INK, weight="medium", path_effects=self._halo(), zorder=8)

    def fill(self, geojson_geom, color, alpha=1.0, edge="white", lw=0.5, hatch=None, z=3, clip=True):
        g = project(geojson_geom if hasattr(geojson_geom, "geom_type") else shape(geojson_geom))
        if not g.is_valid:
            g = g.buffer(0)
        p = geom_path(g)
        if p is None:
            return g
        patch = PathPatch(p, facecolor="none" if hatch else color, edgecolor=color if hatch else edge, lw=1.4 if hatch else lw, hatch=hatch, alpha=alpha, zorder=z)
        self.ax.add_patch(patch)
        if clip:
            patch.set_clip_path(self.clip)
        return g

    def contour(self, lon, lat, val, levels, colors):
        X, Y = T.transform(lon, lat)
        cs = self.ax.contourf(X, Y, val, levels=levels, colors=colors, extend="neither", zorder=3)
        cs.set_clip_path(self.clip)

    def point(self, lon, lat, color, size=6, marker="o", z=9, edge="white"):
        x, y = T.transform(lon, lat)
        if self.ext[0] < x < self.ext[2] and self.ext[1] < y < self.ext[3] and (not self.region or self.land.buffer(15000).contains(Point(x, y))):
            self.ax.plot(x, y, marker, ms=size, color=color, mec=edge, mew=.6, zorder=z)
            return True
        return False

    def text(self, lon, lat, s, **k):
        x, y = T.transform(lon, lat)
        if self.ext[0] < x < self.ext[2] and self.ext[1] < y < self.ext[3]:
            self.ax.text(x, y, s, **{"fontsize": 13, "weight": "bold", "ha": "center", "va": "center", "color": INK, "path_effects": self._halo(3.5), "zorder": 12, **k})

    def callouts(self, items, lon, lat, covered, fontsize=11):
        """City labels kept off the colored data. Each goes to the nearest open spot, with a thin line back to its dot.
        items: [(text, lon, lat)], most important first; covered: True where the grid is colored in."""
        from scipy.ndimage import uniform_filter
        from scipy.spatial import cKDTree
        from shapely import contains_xy
        x0, y0, x1, y1 = self.ext; c = (x1 - x0) / 600                     # placement grid: 600 cells across the map
        gx, gy = np.arange(x0 + c / 2, x1, c), np.arange(y0 + c / 2, y1, c); X, Y = np.meshgrid(gx, gy)
        cell = lambda x, y: (np.clip(((np.asarray(y) - y0) / c).astype(int), 0, len(gy) - 1), np.clip(((np.asarray(x) - x0) / c).astype(int), 0, len(gx) - 1))
        px, py = T.transform(lon, lat); ok = np.isfinite(px) & np.isfinite(py)
        _, near = cKDTree(np.column_stack([px[ok], py[ok]])).query(np.column_stack([X.ravel(), Y.ravel()]))
        data = (covered[ok][near].reshape(X.shape) & contains_xy(self.land, X, Y)).astype(float)
        lines = np.zeros_like(data)
        for g in self.states.values():
            b = g.boundary; q = [b.interpolate(d) for d in np.arange(0, b.length, c)]
            lines[cell([k.x for k in q], [k.y for k in q])] = 1
        pts = [(s, *T.transform(lo, la)) for s, lo, la in items]
        taken = np.zeros_like(data); r = self.fig.canvas.get_renderer(); inv = self.ax.transData.inverted()
        for _, x, y in pts:
            taken[(abs(X - x) < 1.5 * c) & (abs(Y - y) < 1.5 * c)] = 1
        for s, x, y in pts:
            t = self.ax.text(x, y, s, fontsize=fontsize, weight="bold", ha="center", va="center", color=INK, path_effects=self._halo(3.5), zorder=12)
            (a0, b0), (a1, b1) = inv.transform(t.get_window_extent(r)); w, h = (a1 - a0) / 2, (b1 - b0) / 2
            size = (int(2 * h / c) + 4, int(2 * w / c) + 4)
            share = lambda k: uniform_filter(k, size, mode="constant")
            gap = np.hypot(np.maximum(abs(X - x) - w, 0), np.maximum(abs(Y - y) - h, 0)) / c      # cells from the dot to the label's edge
            cost = gap + 400 * share(data) + 60 * share(lines)
            cost[(share(taken) > 1e-6) | (X - w < x0 + c) | (X + w > x1 - c) | (Y - h < y0 + c) | (Y + h > y1 - c) | (gap < 2)] = np.inf
            for n in np.argsort(cost, axis=None)[:6000]:
                cx, cy = X.flat[n], Y.flat[n]; ex, ey = np.clip(x, cx - w, cx + w), np.clip(y, cy - h, cy + h)
                f = np.linspace(0, 1, 120); path = cell(x + (ex - x) * f, y + (ey - y) * f)
                clear = np.hypot(X[path] - x, Y[path] - y) > 3.5 * c                               # ignore the city's own dot
                if np.isfinite(cost.flat[n]) and not taken[path][clear].any():
                    break
            else:
                t.remove(); continue                                     # no room anywhere: leave this city off
            t.set_position((cx, cy)); taken[(abs(X - cx) < w + c) & (abs(Y - cy) < h + c)] = 1; taken[path] = 1
            self.ax.plot([x, ex], [y, ey], color=INK, lw=.9, zorder=11, path_effects=self._halo(2.2))
            self.ax.plot(x, y, "o", ms=4.5, color=INK, mec="white", mew=.7, zorder=13)

    def tags(self, items):
        """White labels with colored borders, as on the BWO Daily Weather Hazards map.
        items: [(text, color, projected area)], most important first; each goes in the most open spot of its area."""
        x0, y0, x1, y1 = self.ext; u = (x1 - x0) / 100; placed = []
        for text, color, g in items:
            g = g.intersection(box(*self.ext))
            if g.is_empty:
                continue
            big = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
            p = big.representative_point() if big.area else big.centroid
            w, h = len(text) * .98 + 2.4, 3.1
            hit = lambda a, b: any(abs(a - q[0]) < (w + q[2]) / 2 * u + .4 * u and abs(b - q[1]) < (h + .5) * u for q in placed)
            opts = [(0, 0)] + [(dx, dy) for r in range(1, 9) for dy in (r * 3.7, -r * 3.7) for dx in (0, 7, -7)]
            for dx, dy in opts:
                cx = min(max(p.x + dx * u, x0 + (w / 2 + .5) * u), x1 - (w / 2 + .5) * u); cy = min(max(p.y + dy * u, y0 + h * u), y1 - h * u)
                if not hit(cx, cy):
                    break
            else:
                continue
            placed.append((cx, cy, w))
            if np.hypot(cx - p.x, cy - p.y) > 2 * u:
                self.ax.plot([p.x, cx], [p.y, cy], color=color, lw=1.4, zorder=14); self.ax.plot(p.x, p.y, "o", ms=4.5, color=color, zorder=14)
            self.ax.text(cx, cy, text, ha="center", va="center", fontsize=11.5, weight="bold", color=INK, zorder=15,
                         bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.3", facecolor="white", edgecolor=color, lw=1.8))

    def sites(self, sites):
        """Client locations: [(name, lat, lon), ...]"""
        for name, lat, lon in sites:
            x, y = T.transform(lon, lat)
            self.ax.plot(x, y, "D", ms=9, color=TEAL, mec="white", mew=1.5, zorder=13)
            self.ax.annotate(name, (x, y), xytext=(9, 0), textcoords="offset points", va="center", fontsize=12.5, weight="bold", color=NAVY, path_effects=self._halo(3.5), zorder=13)

    def front(self, coords, kind, raised=False):
        """Weather front with pips on the left of the drawing direction, which is how NOAA digitizes them."""
        if raised:                                            # 3-D look: shadow, side, then face
            from tv import dark, layers
            for dx, dy, part in layers(self):
                self._front(coords, kind, dx, -dy, {"shadow": lambda c: (0, 0, 0, .16), "side": dark, "face": lambda c: c}[part], {"shadow": 9, "side": 10, "face": 11}[part], 4.4)
        else:
            self._front(coords, kind)

    def _front(self, coords, kind, dx=0, dy=0, tint=lambda c: c, z=10, lw=2.8):
        c = np.array([T.transform(x, y) for x, y, *_ in coords]) + (dx, dy)
        if len(c) < 2:
            return
        seg = np.hypot(*np.diff(c, axis=0).T); d = np.r_[0, np.cumsum(seg)]
        if d[-1] < 50000:
            return
        n = max(int(d[-1] / 12000), 8); s = np.linspace(0, d[-1], n)
        x, y = np.interp(s, d, c[:, 0]), np.interp(s, d, c[:, 1])
        k = np.ones(5) / 5
        if n > 12:
            x[2:-2], y[2:-2] = np.convolve(x, k, "valid"), np.convolve(y, k, "valid")
        blue, red, purple = "#1d4ed8", "#d11f1f", "#7c3aed"
        col = {"cold": blue, "warm": red, "occluded": purple, "trough": "#9a5b13"}.get(kind)
        step = max(int(round((95000 if lw < 3 else 150000) / (d[-1] / n))), 4)
        if kind == "stationary":
            for j, i in enumerate(range(0, n - 1, step)):
                self.ax.plot(x[i:i + step + 1], y[i:i + step + 1], color=tint((blue, red)[j % 2]), lw=lw, zorder=z, solid_capstyle="butt")
        else:
            self.ax.plot(x, y, color=tint(col), lw=lw, ls=(0, (4, 2.5)) if kind == "trough" else "-", zorder=z)
        if kind == "trough":
            return
        size = (self.ext[2] - self.ext[0]) * (.0075 if lw < 3 else .0095)
        for j, i in enumerate(range(step // 2, n - 1, step)):
            t = np.array([x[min(i + 1, n - 1)] - x[i - 1], y[min(i + 1, n - 1)] - y[i - 1]]); t /= np.hypot(*t) or 1
            nrm = np.array([-t[1], t[0]]); o = np.array([x[i], y[i]])
            tri = {"cold": True, "warm": False}.get(kind, j % 2 == 0); colr = col
            if kind == "stationary":
                colr = blue if tri else red; nrm = nrm if tri else -nrm
            if tri:
                pts = [o - t * size, o + t * size, o + nrm * size * 1.6]
            else:
                a = np.linspace(0, np.pi, 16); pts = [o + t * size * np.cos(v) + nrm * size * np.sin(v) for v in a]
            self.ax.add_patch(plt.Polygon(pts, facecolor=tint(colr), edgecolor="none" if z == 9 else tint(colr), zorder=z + 1 if lw < 3 else z))

    def legend(self, heading, items, notes=(), columns=1):
        """items: (label, color[, style]); style 'hatch', 'line', 'dot', or 'swatch'. notes: up to 4 short bullets."""
        f, x, y = self.fig, 0.785, 0.79
        f.text(x, y, heading, fontsize=14.5, weight="bold", color=NAVY, va="top"); y -= 0.052 + .022 * heading.count("\n")
        step = 0.037 if len(items) <= 12 else 0.030
        for it in items:
            label, color, style = (*it, "swatch")[:3]
            if style == "group":
                f.text(x, y, label, fontsize=12, weight="bold", color=INK, va="center"); y -= step; continue
            if style == "dot":
                f.add_artist(plt.Line2D([x + .011], [y], marker="o", ms=10, color=color, mec="white", transform=f.transFigure))
            elif style in ("line", "dash"):
                f.add_artist(plt.Line2D([x, x + .022], [y, y], lw=3, ls="-" if style == "line" else (0, (3, 1.6)), color=color, transform=f.transFigure))
            else:
                f.patches.append(Rectangle((x, y - .0115), .022, .023, transform=f.transFigure, facecolor="none" if style == "hatch" else color,
                                           edgecolor=color if style == "hatch" else "#9aa7b5", lw=1.2 if style == "hatch" else .5, hatch="////" if style == "hatch" else None))
            f.text(x + .031, y, label, fontsize=12.5, color=INK, va="center"); y -= step
        if notes:
            y -= 0.012
            f.patches.append(Rectangle((x, y), .185, .0015, transform=f.transFigure, facecolor=RULE)); y -= .022
            f.text(x, y, "Key points", fontsize=14.5, weight="bold", color=NAVY, va="top"); y -= .045
            for n in notes:
                w = textwrap.wrap(n, 33)
                need = len(w) * .0245 + .012
                if y - need < .07:
                    raise SystemExit("Key points do not fit beside the legend: shorten or remove one.")
                f.patches.append(Rectangle((x, y - need + .016), .0025, need - .018, transform=f.transFigure, facecolor=TEAL))
                f.text(x + .011, y, "\n".join(w), fontsize=12.5, color=INK, va="top", linespacing=1.35); y -= need + .006

    def save(self, path, source, updated=None):
        f = self.fig
        f.patches.append(Rectangle((0.03, 0.052), 0.94, 0.0015, transform=f.transFigure, facecolor=RULE))
        f.text(0.03, 0.033, f"Source: {source}", fontsize=10.5, color=MUTED, va="center")
        f.text(0.97, 0.033, (f"Data updated {updated}  ·  " if updated else "") + "bwoweather.com", fontsize=10.5, color=MUTED, va="center", ha="right")
        f.savefig(path, dpi=150, facecolor="white"); plt.close(f)
