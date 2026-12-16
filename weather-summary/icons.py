"""Vector weather icons built from shapely geometry in unit coords (about -1..1).

icon_shapes(kind) -> list of (geometry, facecolor, edgecolor, linewidth)
draw_icon(ax, kind, cx, cy, s, zorder, transform=None)
"""
import math
from shapely.geometry import Point, Polygon, LineString, box
from shapely.ops import unary_union
from shapely import affinity
from matplotlib.patches import PathPatch
from matplotlib.path import Path

WHITE, CLOUD_EDGE, DARK = "#ffffff", "#5b6472", "#3d4451"
CLOUD_DARK = "#8a93a3"


def _cloud(dx=0, dy=0, sc=1.0):
    g = unary_union([Point(-0.42, -0.02).buffer(0.34), Point(0.02, 0.2).buffer(0.46),
                     Point(0.46, 0.0).buffer(0.32), box(-0.42, -0.36, 0.46, 0.0).buffer(0.0)])
    g = unary_union([g, box(-0.42, -0.36, 0.46, -0.02)]).buffer(0.04).buffer(-0.04)
    g = affinity.scale(g, sc, sc, origin=(0, 0))
    return affinity.translate(g, dx, dy)


def _drop(x, y, r=0.11):
    circ = Point(x, y).buffer(r)
    tip = Polygon([(x - r * 0.95, y + r * 0.2), (x + r * 0.95, y + r * 0.2), (x, y + r * 2.6)])
    return unary_union([circ, tip])


def _wave(y, amp=0.08, x0=-0.85, x1=0.85, w=0.075):
    pts = [(x0 + (x1 - x0) * i / 40, y + amp * math.sin(i / 40 * 4 * math.pi)) for i in range(41)]
    return LineString(pts).buffer(w, cap_style=1)


def _bolt(dx=0, dy=0, sc=1.0):
    p = Polygon([(0.08, 0.35), (-0.22, -0.08), (0.0, -0.08), (-0.12, -0.5), (0.24, 0.02), (0.03, 0.02), (0.16, 0.35)])
    return affinity.translate(affinity.scale(p, sc, sc, origin=(0, 0)), dx, dy)


def _snowflake(sc=0.8, w=0.07):
    parts = []
    for k in range(6):
        a = k * math.pi / 3
        ex, ey = sc * math.cos(a), sc * math.sin(a)
        parts.append(LineString([(0, 0), (ex, ey)]))
        for t in (0.5, 0.75):
            bx, by = ex * t, ey * t
            for da in (0.7, -0.7):
                L = sc * (0.32 if t == 0.5 else 0.22)
                parts.append(LineString([(bx, by), (bx + L * math.cos(a + da), by + L * math.sin(a + da))]))
    return unary_union([p.buffer(w, cap_style=1) for p in parts])


def _sun(r=0.38):
    rays = [Polygon([(math.cos(a - 0.16) * (r + 0.08), math.sin(a - 0.16) * (r + 0.08)),
                     (math.cos(a) * (r + 0.42), math.sin(a) * (r + 0.42)),
                     (math.cos(a + 0.16) * (r + 0.08), math.sin(a + 0.16) * (r + 0.08))])
            for a in [i * math.pi / 4 for i in range(8)]]
    return Point(0, 0).buffer(r), unary_union(rays)


def icon_shapes(kind, accent):
    """Shapes for an icon. accent = category color."""
    S = []
    if kind == "tornado":
        S.append((_cloud(0, 0.42, 0.95), CLOUD_DARK, DARK, 1.4))
        funnel = unary_union([LineString([(-0.42 + i * 0.07, 0.06 - i * 0.17), (0.42 - i * 0.04, 0.06 - i * 0.17)])
                              .buffer(0.065, cap_style=1) for i in range(5)])
        funnel = unary_union([funnel, LineString([(0.12, -0.62), (0.2, -0.8)]).buffer(0.06, cap_style=1)])
        S.append((funnel, WHITE, DARK, 1.2))
    elif kind == "severe":
        S.append((_cloud(0, 0.28), CLOUD_DARK, DARK, 1.4))
        S.append((_bolt(0.02, -0.35, 1.05), "#ffd43b", DARK, 1.2))
    elif kind in ("heavy_rain", "in_progress"):
        S.append((_cloud(0, 0.3), WHITE, CLOUD_EDGE, 1.4))
        for x in (-0.38, 0.0, 0.38):
            S.append((affinity.rotate(_drop(x, -0.55), 18, origin=(x, -0.5)), "#7cc4f0", "#2a6f97", 1.0))
    elif kind == "flash_flood":
        S.append((_cloud(0, 0.38, 0.9), WHITE, CLOUD_EDGE, 1.4))
        S.append((_drop(-0.22, -0.18, 0.09), "#7cc4f0", "#2a6f97", 1.0))
        S.append((_drop(0.22, -0.18, 0.09), "#7cc4f0", "#2a6f97", 1.0))
        S.append((_wave(-0.45), "#7cc4f0", "#2a6f97", 1.0))
        S.append((_wave(-0.72), "#7cc4f0", "#2a6f97", 1.0))
    elif kind == "river_flood":
        house = unary_union([box(-0.32, -0.15, 0.32, 0.3), Polygon([(-0.45, 0.28), (0, 0.65), (0.45, 0.28)])])
        S.append((house, "#fff4d6", DARK, 1.3))
        S.append((box(-0.08, -0.15, 0.08, 0.1), "#b07b4f", DARK, 1.0))
        for y in (-0.25, -0.52, -0.79):
            S.append((_wave(y), "#7cc4f0", "#2a6f97", 1.0))
    elif kind == "snow":
        S.append((_snowflake(), WHITE, "#1e4e8c", 1.0))
    elif kind == "blizzard":
        S.append((affinity.translate(_snowflake(0.5, 0.06), -0.3, 0.25), WHITE, "#1e4e8c", 1.0))
        for i, y in enumerate((-0.25, -0.5, -0.75)):
            S.append((LineString([(-0.8 + i * 0.1, y), (0.6, y)]).buffer(0.06, cap_style=1), WHITE, "#1e4e8c", 1.0))
    elif kind == "ice":
        S.append((_cloud(0, 0.35), WHITE, CLOUD_EDGE, 1.4))
        for x, L in ((-0.35, 0.45), (0.0, 0.65), (0.35, 0.4)):
            S.append((Polygon([(x - 0.1, -0.1), (x + 0.1, -0.1), (x, -0.1 - L)]), "#d0bfff", "#5f3dc4", 1.0))
    elif kind == "wind":
        for y, L in ((0.35, 0.9), (0.0, 1.2), (-0.35, 0.7)):
            pts = [(-0.75 + t * L, y) for t in (0, 0.5, 1)]
            cx, cy = pts[-1][0], y + 0.15
            arc = [(cx + 0.15 * math.cos(a), cy + 0.15 * math.sin(a)) for a in [-math.pi / 2 + k * 0.35 for k in range(14)]]
            S.append((LineString(pts + arc).buffer(0.07, cap_style=1), WHITE, DARK, 1.1))
    elif kind == "cold":
        tube = unary_union([box(-0.1, -0.3, 0.1, 0.65).buffer(0.08), Point(0, -0.5).buffer(0.25)])
        S.append((tube, WHITE, DARK, 1.3))
        S.append((unary_union([box(-0.05, -0.4, 0.05, 0.0), Point(0, -0.5).buffer(0.16)]), "#4dabf7", "none", 0))
        S.append((affinity.translate(_snowflake(0.28, 0.045), 0.5, 0.4), WHITE, "#1e4e8c", 0.8))
    elif kind == "heat":
        core, rays = _sun()
        S.append((rays, "#ffd43b", "#d9480f", 1.1))
        S.append((core, "#ffa94d", "#d9480f", 1.3))
    elif kind == "fire":
        flame = Polygon([(0, 0.85), (0.3, 0.35), (0.45, -0.1), (0.35, -0.5), (0, -0.7), (-0.35, -0.5), (-0.45, -0.1),
                         (-0.2, 0.15), (-0.15, 0.5)]).buffer(0.05)
        inner = affinity.scale(flame, 0.5, 0.55, origin=(0, -0.65))
        S.append((flame, "#ff6b35", "#9c2b00", 1.3))
        S.append((inner, "#ffd43b", "none", 0))
    elif kind == "fog":
        S.append((_cloud(0, 0.35, 0.85), WHITE, CLOUD_EDGE, 1.3))
        for i, y in enumerate((-0.2, -0.45, -0.7)):
            S.append((LineString([(-0.7 + 0.15 * (i % 2), y), (0.7 - 0.15 * (i % 2), y)]).buffer(0.06, cap_style=1),
                      WHITE, CLOUD_EDGE, 1.0))
    elif kind == "tropical":
        arms = unary_union([Point(0, 0).buffer(0.3)] + [affinity.rotate(
            Polygon([(0, 0.25), (0.55, 0.7), (0.1, 0.75), (-0.2, 0.3)]), a, origin=(0, 0)) for a in (0, 180)])
        S.append((arms, WHITE, DARK, 1.3))
        S.append((Point(0, 0).buffer(0.12), accent, DARK, 1.0))
    else:
        S.append((_cloud(), WHITE, CLOUD_EDGE, 1.4))
    return S


def _patch(geom, **kw):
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


def draw_icon(ax, kind, cx, cy, s, accent, zorder=10, transform=None):
    for geom, fc, ec, lw in icon_shapes(kind, accent):
        g = affinity.translate(affinity.scale(geom, s, s, origin=(0, 0)), cx, cy)
        kw = dict(facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder, joinstyle="round")
        if transform is not None:
            kw["transform"] = transform
        ax.add_patch(_patch(g, **kw))
