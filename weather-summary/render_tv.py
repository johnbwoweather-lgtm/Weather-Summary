"""TV-broadcast style U.S. significant-weather graphic (16:9).

Usage: python3 render_tv.py events.json out.png
Needs states.geojson and icons.py next to this script.
"""
import json, sys, os, textwrap, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import PathPatch, Circle, FancyBboxPatch, Rectangle, Polygon as MPoly
from matplotlib.path import Path
from matplotlib.colors import to_rgb, LinearSegmentedColormap
import matplotlib.patheffects as pe
from pyproj import Transformer
from shapely.geometry import shape, Polygon, MultiPolygon, box
import shapely, shapely.affinity

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from icons import draw_icon
from logo import draw_logo

for f in font_manager.findSystemFonts():
    if "Inter" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]

TO_ALBERS = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
proj = lambda g: shapely.transform(g, lambda c: np.column_stack(TO_ALBERS.transform(c[:, 0], c[:, 1])))

STYLE = {
    "tornado": "#ff3b30", "severe": "#ff9500", "flash_flood": "#34c759", "river_flood": "#00c7be",
    "heavy_rain": "#30d158", "snow": "#5ac8fa", "ice": "#bf5af2", "blizzard": "#a4c8ff", "wind": "#ffcc00",
    "cold": "#64d2ff", "heat": "#ff6b00", "fire": "#ff453a", "fog": "#c7c7cc", "tropical": "#ff2d92",
    "in_progress": "#aeb6c4",
}
BANNER = os.environ.get("BWO_BANNER", "#0a8fa8")
NAVY, NAVY2, LANDC, STATE, COAST = "#5a8bc0", "#8fbbe6", "#e8eef5", "#a9bcd3", "#0d3f78"


def lighten(c, f):
    r, g, b = to_rgb(c)
    return (r + (1 - r) * f, g + (1 - g) * f, b + (1 - b) * f)


def gpatch(geom, **kw):
    polys = getattr(geom, "geoms", [geom])
    verts, codes = [], []
    for p in polys:
        if p.is_empty or p.geom_type != "Polygon":
            continue
        for ring in [p.exterior, *p.interiors]:
            pts = list(ring.coords)
            verts += pts
            codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), **kw)


def main(events_path, out_path, brand="BLUE WATER OUTLOOK"):
    data = json.load(open(events_path))
    global BANNER
    BANNER = data.get("banner", BANNER)
    BANNER_EDGE = data.get("banner_edge", "#05566a")
    skip = ("Alaska", "Hawaii", "Puerto Rico", "United States Virgin Islands", "Guam",
            "Commonwealth of the Northern Mariana Islands", "American Samoa")
    states = [proj(shape(f["geometry"])) for f in json.load(open(os.path.join(HERE, "states.geojson")))["features"]
              if f["properties"].get("name") not in skip]
    land = MultiPolygon([g for s in states for g in getattr(s, "geoms", [s])]).buffer(0).simplify(3000)
    land_clip = land.buffer(25000)

    W, H = 16, 9
    fig = plt.figure(figsize=(W, H), dpi=150)
    # background gradient
    bg = fig.add_axes([0, 0, 1, 1]); bg.axis("off")
    grad = np.linspace(0, 1, 256).reshape(-1, 1)
    bg.imshow(grad, aspect="auto", cmap=LinearSegmentedColormap.from_list("g", [NAVY, NAVY2]), extent=[0, 1, 0, 1])
    bg.set_xlim(0, 1); bg.set_ylim(0, 1)
    # subtle radial glow behind map
    yy, xx = np.mgrid[0:1:200j, 0:1:200j]
    glow = np.exp(-(((xx - 0.36) / 0.38) ** 2 + ((yy - 0.5) / 0.45) ** 2))
    bg.imshow(glow, extent=[0, 1, 0, 1], origin="lower", cmap=LinearSegmentedColormap.from_list(
        "w", [(1, 1, 1, 0), (1, 1, 1, 0.16)]), aspect="auto", zorder=1)

    # ---- map
    x0, y0, x1, y1 = -2520000, 230000, 2310000, 3200000
    ax = fig.add_axes([0.006, 0.065, 0.672, 0.83]); ax.axis("off"); ax.set_anchor("N")
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal")
    ax.patch.set_alpha(0)
    # coastal glow
    for b, a in ((60000, 0.05), (35000, 0.07), (15000, 0.10)):
        ax.add_patch(gpatch(land.buffer(b), facecolor=COAST, alpha=a, edgecolor="none", zorder=1))
    ax.add_patch(gpatch(shapely.affinity.translate(land, 18000, -24000), facecolor="#16365e", alpha=0.45,
                        edgecolor="none", zorder=1.5))
    ax.add_patch(gpatch(land, facecolor=LANDC, edgecolor="none", zorder=2))
    for s in states:
        ax.add_patch(gpatch(s.simplify(3000), facecolor="none", edgecolor=STATE, linewidth=0.7, zorder=3))
    ax.add_patch(gpatch(land, facecolor="none", edgecolor=COAST, linewidth=1.4, zorder=3.2))

    events = data["events"][:8]
    for ev in events:
        col = STYLE.get(ev["category"], "#cccccc")
        anchor = None
        if ev.get("polygon"):
            poly = proj(Polygon(ev["polygon"])).buffer(55000).buffer(-30000).intersection(land_clip)
            prog = ev["category"] == "in_progress"
            for b, a in ((70000, 0.07), (40000, 0.12), (15000, 0.2)):
                ax.add_patch(gpatch(poly.buffer(b).intersection(land_clip.buffer(40000)), facecolor=col,
                                    alpha=a, edgecolor="none", zorder=4))
            ax.add_patch(gpatch(poly, facecolor=col, alpha=0.18 if prog else 0.36, edgecolor="none", zorder=4.5,
                                hatch="///" if prog else None))
            ax.add_patch(gpatch(poly, facecolor="none", edgecolor=col, linewidth=2.2,
                                linestyle=(0, (5, 3)) if prog else "-", zorder=5))
            anchor = poly.representative_point().coords[0]
        if ev.get("note"):
            nx, ny = TO_ALBERS.transform(*ev["note_at"]) if ev.get("note_at") else (anchor if anchor else (None, None))
            if nx is not None:
                r, g, b = to_rgb(col)
                dark = (r * 0.55, g * 0.55, b * 0.55)
                ax.text(nx, ny, ev["note"].upper(), ha="center", va="center", fontsize=10.5, weight="heavy",
                        style="italic", color=dark, zorder=9.6, linespacing=1.05,
                        path_effects=[pe.withStroke(linewidth=4.5, foreground="white")])
        for p in ev.get("points", []):
            px, py = TO_ALBERS.transform(p["lon"], p["lat"]); kind = p.get("kind")
            if kind == "tornado":
                big = p.get("mag") in ("EF2", "EF3", "EF4", "EF5")
                ax.plot(px, py, marker="v", ms=11 if big else 6.5, color="#ff3b30", mec="white", mew=1.1, zorder=8)
            elif kind == "snow":
                ax.plot(px, py, marker="*", ms=12, color="white", mec="#1e4e8c", mew=0.8, zorder=8)
            else:
                ax.plot(px, py, marker="o", ms=5.5, color="#7cc4f0", mec="white", mew=0.8, zorder=8)
            if p.get("label"):
                t = ax.annotate(p["label"].upper(), (px, py), xytext=(8, -12), textcoords="offset points",
                                fontsize=8.4, color="#0b2e5c", weight="heavy", zorder=9,
                                bbox=dict(boxstyle="square,pad=0.28", fc="white", ec=col, lw=1.2))
        if ev.get("note_at"):
            anchor = TO_ALBERS.transform(*ev["note_at"])
        if ev.get("label_at"):
            bx, by = TO_ALBERS.transform(*ev["label_at"])
            R = 105000
            if anchor:
                ax.plot([bx, anchor[0]], [by, anchor[1]], color="#36557d", lw=1.2, alpha=0.8, zorder=6)
            ax.add_patch(Circle((bx, by), R * 1.25, facecolor=col, alpha=0.25, edgecolor="none", zorder=9.5))
            ax.add_patch(Circle((bx, by), R, facecolor="white", edgecolor=col, linewidth=3.2, zorder=10))
            draw_icon(ax, ev["category"], bx, by, R * 0.72, col, zorder=11)
            tx, ty = bx + R * 0.78, by + R * 0.78
            ax.add_patch(Circle((tx, ty), 44000, facecolor=col, edgecolor="white", linewidth=1.6, zorder=12))
            ax.text(tx, ty, str(ev["id"]), ha="center", va="center", color="white", fontsize=10, weight="heavy", zorder=13)

    # ---- header
    hdr = fig.add_axes([0, 0, 1, 1], facecolor="none"); hdr.axis("off"); hdr.set_xlim(0, 1); hdr.set_ylim(0, 1)
    ttl = hdr.text(0.022, 0.946, data.get("title", "LAST WEEK’S SIGNIFICANT WEATHER"), fontsize=26, weight="heavy", style="italic", color="white",
             va="center", zorder=3)
    fig.canvas.draw()
    bb = ttl.get_window_extent(); fw = fig.bbox.width
    tx0, tx1 = bb.x0 / fw, bb.x1 / fw
    pad = tx0 - 0.004
    hdr.add_patch(MPoly([(0.004, 0.905), (tx1 + pad, 0.905), (tx1 + pad, 0.985), (0.004, 0.985)], closed=True,
                        facecolor=BANNER, edgecolor=BANNER_EDGE, linewidth=3.5, joinstyle="miter", zorder=1.5))
    hdr.add_patch(FancyBboxPatch((0.8, 0.948), 0.185, 0.04, boxstyle="round,pad=0,rounding_size=0.008",
                                 facecolor="white", edgecolor="none", zorder=3))
    draw_logo(fig, [0.809, 0.955, 0.167, 0.026])
    hdr.text(0.985, 0.921, data["period_label"].upper(), fontsize=15, weight="heavy", color="white", ha="right",
             va="center", zorder=3)
    hdr.text(0.985, 0.894, data["compiled"], fontsize=9, color="#dce8f7", ha="right", va="center", zorder=3)

    # ---- right event panel
    px0, px1, ptop, pbot = 0.682, 0.988, 0.878, 0.072
    n = len(events)
    gap = 0.008
    th = (ptop - pbot - gap * (n - 1)) / max(n, 1)
    for i, ev in enumerate(events):
        col = STYLE.get(ev["category"], "#cccccc")
        ty = ptop - (i + 1) * th - i * gap
        hdr.add_patch(FancyBboxPatch((px0, ty), px1 - px0, th, boxstyle="round,pad=0,rounding_size=0.006",
                                     facecolor="white", alpha=0.95, edgecolor="#9db8d8", linewidth=0.8, zorder=2))
        hdr.add_patch(Rectangle((px0, ty), 0.006, th, facecolor=col, edgecolor="none", zorder=3))
        iw = th * 0.78 * H / W
        iax = fig.add_axes([px0 + 0.012, ty + th * 0.11, iw, th * 0.78]); iax.axis("off"); iax.set_zorder(5)
        iax.set_xlim(-1.25, 1.25); iax.set_ylim(-1.25, 1.25); iax.set_aspect("equal")
        iax.add_patch(Circle((0, 0), 1.2, facecolor="white", edgecolor=col, linewidth=2))
        draw_icon(iax, ev["category"], 0, 0, 0.82, col, zorder=3)
        tx = px0 + 0.02 + iw
        hdr.text(tx, ty + th - 0.012, f"{ev['id']}  {ev['title'].upper()}", fontsize=9.2 if len(ev['title']) > 28 else 10, weight="heavy",
                 color="#0b2e5c", va="top", zorder=4)
        hdr.text(px1 - 0.008, ty + th - 0.012, ev["dates"].upper(), fontsize=8.5, weight="heavy", color=col,
                 ha="right", va="top", zorder=4)
        hdr.text(tx, ty + th - 0.037, textwrap.fill(ev["summary"], 78), fontsize=7.4, color="#34475f", va="top",
                 linespacing=1.3, zorder=4)

    # ---- ticker
    hdr.add_patch(Rectangle((0, 0), 1, 0.05, facecolor="#0b2e5c", zorder=2))
    hdr.add_patch(Rectangle((0, 0), 0.165, 0.05, facecolor=BANNER, zorder=3))
    hdr.text(0.0825, 0.025, data.get("ticker_label", "LAST WEEK’S IMPACTS"), fontsize=10, weight="heavy", color="white", ha="center", va="center", zorder=4)
    tick = "   •   ".join(f"{e['title'].upper()}" for e in events)
    hdr.text(0.177, 0.025, tick, fontsize=9.2, weight="bold", color="#e6eefb", va="center", zorder=4, clip_on=True)
    hdr.text(0.988, 0.062, data.get("footnote", "Preliminary. NWS storm reports, NWS/WPC products and news coverage; areas approximate."),
             fontsize=7.5, color="#1f3b5c", ha="right", va="center", zorder=4)
    fig.savefig(out_path, dpi=150)
    print("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
