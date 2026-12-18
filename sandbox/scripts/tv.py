"""TV-style forecast map: pressure, 1000-500 mb thickness and precipitation type over satellite terrain.

draw(path, when, fields, ...) takes fields on one regular latitude/longitude grid (rows north to south):
  slp (mb), thick (dam), rate (in/hr), snow, mix, rain (0 to 1 flags)."""
import os
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter, minimum_filter
from pyproj import Transformer
from basemap import HERE, NAVY, TEAL, T, plt, pe
from logo import draw_logo
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch, PathPatch, Rectangle
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D

W, H = 2400, 1350
EXT = (-2.95e6, -0.16e6, 3.0e6, -0.16e6 + 5.95e6 * 9 / 16)       # EPSG:5070, the site's usual projection
BAR = .112                                                      # height of the strip along the bottom
RATE = [.01, .03, .08, .2, .4, .8]                              # inches of water per hour
RAIN = ["#5fd35f", "#37b43c", "#1f8f2b", "#f5e13c", "#f39a1e", "#e0261c"]
SNOW = ["#a9dcfb", "#6fb7f5", "#3d86ea", "#2556cf", "#1c36a0", "#1c36a0"]
MIX = ["#f9a8d8", "#f26abf", "#e02f9f", "#b0187c", "#b0187c", "#b0187c"]
STROKE = lambda w, c="black", a=1: [pe.withStroke(linewidth=w, foreground=c, alpha=a)]


def mesh(nx, ny):
    x0, y0, x1, y1 = EXT
    X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) / nx * (x1 - x0), y1 - (np.arange(ny) + .5) / ny * (y1 - y0))
    return X, Y, *Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True).transform(X, Y)


def precip(rate, kinds, r, c):
    """One RGBA layer; each spot takes the color of whichever type dominates there."""
    amt = cv2.GaussianBlur(map_coordinates(rate, [r, c], order=1, mode="nearest").astype("f4"), (0, 0), 1.6)
    wet = (rate > RATE[0] / 3).astype(float)                      # flags only mean something where something falls
    part = [gaussian_filter(k * wet, .6) for k in kinds]
    which = np.argmax(np.stack([cv2.GaussianBlur(map_coordinates(p, [r, c], order=1, mode="nearest").astype("f4"), (0, 0), 2) for p in part]), axis=0)
    f = lambda a: cv2.resize(a.astype("f4"), (W, H), interpolation=cv2.INTER_CUBIC)
    step = np.digitize(f(amt), RATE)
    which = np.argmax(np.stack([f(which == i) for i in range(3)]), axis=0)
    table = np.array([[(0, 0, 0)] + [to_rgb(x) for x in cols] for cols in (RAIN, SNOW, MIX)], "f4")
    rgb, al = table[which, step], np.where(step == 0, 0, np.where(step == 1, .74, .86)).astype("f4")
    al = cv2.GaussianBlur(al, (0, 0), .9); rgb = cv2.GaussianBlur(rgb * (step > 0)[..., None].astype("f4"), (0, 0), .9) / np.maximum(cv2.GaussianBlur((step > 0).astype("f4"), (0, 0), .9), 1e-3)[..., None]
    return np.dstack([np.clip(rgb, 0, 1), al]), which, step


def centers(slp, X, Y):
    """Main highs and lows: the most extreme point within about 550 miles, and clearly different from its surroundings."""
    x0, y0, x1, y1 = EXT; dx = (x1 - x0) / slp.shape[1]; n = int(1.5e6 / dx) | 1; out = []
    s = gaussian_filter(slp, 8e4 / dx); wide = gaussian_filter(slp, 6e5 / dx)
    for ch, ext, sign in (("H", maximum_filter(s, n), 1), ("L", minimum_filter(s, n), -1)):
        for j, i in zip(*np.where(s == ext)):
            x, y = X[j, i], Y[j, i]; gap = sign * (s[j, i] - wide[j, i])
            if gap > 1.5 and x0 + 2.2e5 < x < x1 - 4.5e5 and y0 + (BAR + .05) * (y1 - y0) < y < y1 - 1.6e5:
                k = max(int(1.2e5 / dx), 1); near = slp[max(0, j - k):j + k + 1, max(0, i - k):i + k + 1]
                out.append((gap, ch, x, y, near.max() if ch == "H" else near.min()))
    keep = []
    for c in sorted(out, reverse=True):
        if sum(k[1] == c[1] for k in keep) < 4 and all(np.hypot(c[2] - k[2], (c[3] - k[3]) * 1.6) > 5.5e5 for k in keep):
            keep.append(c)
    return keep


def letter(ax, ch, x, y, val):
    """Raised H or L with its pressure beside it."""
    tp = TextPath((0, 0), ch, size=1, prop=FontProperties(family="Inter", weight="black")); b = tp.get_extents()
    size = 2.35e5 / b.height; top, mid, side = ("#6fb4ff", "#1554d6", "#06225f") if ch == "H" else ("#ff8076", "#d8140f", "#5e0503")
    at = lambda ox, oy: Affine2D().translate(-b.x0 - b.width / 2, -b.y0 - b.height / 2).scale(size).translate(x + ox, y + oy) + ax.transData
    ax.add_patch(PathPatch(tp, transform=at(2.6e4, -3.0e4), facecolor="black", edgecolor="black", lw=7, alpha=.28, zorder=19))
    for k in range(9, 0, -1):
        ax.add_patch(PathPatch(tp, transform=at(k * 1.9e3, -k * 1.9e3), facecolor=side, edgecolor=side, lw=1, zorder=20))
    face = PathPatch(tp, transform=at(0, 0), facecolor=mid, edgecolor="white", lw=1.6, zorder=21); ax.add_patch(face)
    w, h = b.width * size / 2, b.height * size / 2
    im = ax.imshow(np.linspace(0, 1, 64)[:, None], extent=(x - w, x + w, y - h, y + h), cmap=LinearSegmentedColormap.from_list("f", [top, mid, mid]), aspect="auto", zorder=22, origin="upper")
    im.set_clip_path(tp, at(0, 0))
    ax.text(x + w + 4.5e4, y, f"{val:.0f} mb", fontsize=23, weight="bold", color="white", va="center", path_effects=[pe.withSimplePatchShadow(offset=(1.5, -1.5), alpha=.6), *STROKE(4.5, "black", .75)], zorder=23)
    return x - w - 3e4, y - h - 3e4, x + w + 5.6e5, y + h + 3e4


def isolines(ax, X, Y, Z, levels, fmt, color, boxes, size, **k):
    cs = ax.contour(X, Y, Z, levels=levels, colors=color, **k)
    labels = ax.clabel(cs, fmt=fmt, fontsize=size, inline=False)
    for t in labels:                                              # keep numbers off the H and L, the strip and the edges
        x, y = t.get_position(); x0, y0, x1, y1 = EXT
        if any(a < x < c and b < y < d for a, b, c, d in boxes) or y < y0 + (BAR + .025) * (y1 - y0) or not x0 + 7e4 < x < x1 - 7e4 or y > y1 - 4e4:
            t.set_visible(False)
    return cs, [t for t in labels if t.get_visible()]


def draw(path, when, slp, thick, rate, snow, mix, rain, lat0, lon0, step, source, updated, sample=False):
    """when: local valid time. lat0, lon0: north-west corner of the grid; step: degrees."""
    nx, ny = W // 4, H // 4; X, Y, lon, lat = mesh(nx, ny); r, c = (lat0 - lat) / step, ((lon - lon0) % 360) / step
    on_map = lambda g, s: gaussian_filter(map_coordinates(g, [r, c], order=1, mode="nearest"), s)
    P, K = on_map(slp, 5), on_map(thick, 6)
    f = plt.figure(figsize=(16, 9), facecolor="black"); ax = f.add_axes([0, 0, 1, 1]); ax.axis("off")
    x0, y0, x1, y1 = EXT; box = (x0, x1, y0, y1); pic = lambda a, z: ax.imshow(a, extent=box, zorder=z, aspect="auto", interpolation="antialiased")
    load = lambda n, flag=cv2.IMREAD_COLOR: cv2.imread(os.path.join(HERE, "data", n), flag)
    pic(load("tv_base.jpg")[..., ::-1], 1)
    layer, which, level = precip(rate, (rain, snow, mix), r, c)
    sh = cv2.GaussianBlur(np.roll(layer[..., 3], (5, 4), (0, 1)), (0, 0), 5) * .38                 # soft shadow lifts it off the ground
    pic(np.dstack([np.zeros((H, W, 3), "f4"), sh]), 2); pic(layer, 3)
    pic(cv2.cvtColor(load("tv_lines.png", cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA), 5)
    marks = centers(P, X, Y); boxes = [letter(ax, ch, x, y, v) for _, ch, x, y, v in marks]
    # pressure lines are black over land and white over water
    land = load("tv_land.png", cv2.IMREAD_GRAYSCALE) > 127; lv = np.arange(920, 1084, 4)
    cs, labels = isolines(ax, X, Y, P, lv, "%d", "none", boxes, 12.5, linewidths=0)
    for seg in cs.get_paths():
        for p in seg.to_polygons(closed_only=False):
            if len(p) < 8:
                continue
            ij = np.clip(((p - (x0, y1)) / (x1 - x0, y0 - y1) * (nx, ny)).astype(int), 0, (nx - 1, ny - 1)); on = land[ij[:, 1], ij[:, 0]]
            cut = np.r_[0, np.where(np.diff(on.astype(int)))[0] + 1, len(p)]
            for a, b in zip(cut, cut[1:]):
                q = p[a:min(b + 1, len(p))]; ax.plot(*q.T, color="#0b0b0b" if on[a] else "#e9f1f8", lw=1.7 if on[a] else 1.4, alpha=.92, zorder=7, solid_capstyle="round")
    for t in labels: t.set(color="white", weight="bold", path_effects=STROKE(2.8, "black", .85), zorder=9)
    for lo, hi, col in ((468, 541, "#3f7dff"), (546, 601, "#ff3b30")):
        _, ls = isolines(ax, X, Y, K, np.arange(lo, hi, 6), "%d", col, boxes, 11.5, linewidths=1.7, linestyles=[(0, (5, 3))], zorder=8)
        for t in ls: t.set(weight="bold", path_effects=STROKE(2.8, "white", .9), zorder=9)
    # strip along the bottom: day, key, logo
    b = f.add_axes([0, 0, 1, BAR]); b.axis("off"); b.set_xlim(0, 16); b.set_ylim(0, 9 * BAR); h = 9 * BAR; b.set_zorder(30)
    b.imshow(np.linspace(1, 0, 64)[:, None], extent=(0, 16, 0, h), aspect="auto", cmap=LinearSegmentedColormap.from_list("n", ["#0a2c55", NAVY, "#1a5aa6"]), alpha=.97, zorder=1)
    b.add_patch(Rectangle((0, h - .05), 16, .05, color=TEAL, zorder=3))
    b.add_patch(plt.Polygon([(0, 0), (4.35, 0), (4.6, h), (0, h)], color="#0a8fa8", zorder=2)); b.add_patch(Rectangle((0, h - .05), 4.6, .05, color="white", zorder=3))
    b.text(.32, h * .655, f"{when:%A}".upper(), fontsize=31, weight="black", style="italic", color="white", va="center", zorder=4)
    b.text(.34, h * .25, f"{when:%B %-d, %Y}  ·  {when:%-I %p} CT", fontsize=14, weight="semibold", color="white", va="center", zorder=4)
    x = 4.95
    for name, cols in (("Rain", RAIN), ("Snow", SNOW[:4]), ("Ice / mix", MIX[:4])):
        b.text(x, h * .7, name, fontsize=13, weight="bold", color="white", va="center", zorder=4)
        for i, col in enumerate(cols): b.add_patch(Rectangle((x + i * .235, h * .4), .235, .16, color=col, zorder=4))
        x += len(cols) * .235 + .36
    b.text(4.95, h * .22, "Light to heavy", fontsize=11, color="#cfe0f3", va="center", zorder=4)
    for i, (lab, col, ls) in enumerate((("Pressure (mb)", "white", "-"), ("Thickness, 540 or less (dam)", "#6f9dff", (0, (4, 2))), ("Thickness, above 540 (dam)", "#ff6a61", (0, (4, 2))))):
        y = h * (.76 - i * .26); b.plot([x, x + .42], [y, y], color=col, lw=2.2, ls=ls, zorder=4); b.text(x + .54, y, lab, fontsize=11.5, color="white", va="center", zorder=4)
    b.add_patch(FancyBboxPatch((12.3, h * .40), 3.4, h * .42, boxstyle="round,pad=0,rounding_size=.09", color="white", zorder=4))
    draw_logo(f, [12.5 / 16, BAR * .49, 3.0 / 16, BAR * .24], zorder=40)
    b.text(15.7, h * .2, f"{source} · Data {updated}", fontsize=9.5, color="#cfe0f3", va="center", ha="right", zorder=4)
    if sample:
        ax.text((x0 + x1) / 2, y1 - 2.6e5, "SAMPLE DATA – NOT A FORECAST", fontsize=30, weight="bold", color="#ffe14d", ha="center", path_effects=STROKE(5), zorder=50)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    f.savefig(path, dpi=150); plt.close(f)
