"""3-D look for the TV-style forecast maps: raised fronts, raised H and L, and shaded precipitation, on the usual base map."""
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from pyproj import Transformer
from basemap import INK, NAVY, plt, pe
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.font_manager import FontProperties
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D

RATE = [.01, .03, .08, .2, .4, .8]                              # inches of water per hour
RAIN = ["#7bdc7b", "#3dba43", "#1f8f2b", "#f5e13c", "#f39a1e", "#e0261c"]
SNOW = ["#a9dcfb", "#6fb7f5", "#3d86ea", "#2556cf", "#1c36a0", "#1c36a0"]
MIX = ["#f9a8d8", "#f26abf", "#e02f9f", "#b0187c", "#b0187c", "#b0187c"]
dark = lambda c, k=.45: tuple(v * k for v in to_rgb(c))
light = lambda c, k=.55: tuple(v + (1 - v) * k for v in to_rgb(c))


def precip(m, rate, rain, snow, mix):
    """Shade rain, snow and ice over the U.S. Grids are quarter-degree, rows from 90N, columns from 0E; each spot
    takes the color of whichever type dominates there."""
    x0, y0, x1, y1 = m.ext; W = 2000; H = int(W * (y1 - y0) / (x1 - x0)); nx, ny = W // 4, H // 4
    X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) / nx * (x1 - x0), y1 - (np.arange(ny) + .5) / ny * (y1 - y0))
    lon, lat = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True).transform(X, Y); rc = [(90 - lat) * 4, (lon % 360) * 4]
    at = lambda g, s: cv2.GaussianBlur(map_coordinates(g, rc, order=1, mode="nearest").astype("f4"), (0, 0), s)
    up = lambda a: cv2.resize(a.astype("f4"), (W, H), interpolation=cv2.INTER_CUBIC)
    wet = (rate > RATE[0] / 3).astype(float)                      # the type flags only mean something where something falls
    kind = np.argmax(np.stack([at(gaussian_filter(k * wet, .6), 2) for k in (rain, snow, mix)]), axis=0)
    kind = np.argmax(np.stack([up(kind == i) for i in range(3)]), axis=0); amt = up(at(rate, 1.4)); step = np.digitize(amt, RATE)
    table = np.array([[(1, 1, 1)] + [to_rgb(c) for c in cols] for cols in (RAIN, SNOW, MIX)], "f4")
    on = (step > 0).astype("f4"); soft = cv2.GaussianBlur(on, (0, 0), .9)
    rgb = cv2.GaussianBlur(table[kind, step] * on[..., None], (0, 0), .9) / np.maximum(soft, 1e-3)[..., None]
    # light from the upper left raises each step of intensity
    hill = cv2.GaussianBlur(step.astype("f4"), (0, 0), 3.2); lit = np.clip((hill - np.roll(hill, (4, 4), (0, 1))) * 1.1, -.28, .28)[..., None]
    rgb = np.where(lit > 0, rgb + (1 - rgb) * lit, rgb * (1 + lit)); shade = cv2.GaussianBlur(np.roll(on, (7, 6), (0, 1)), (0, 0), 5) * .42
    for a, z in ((np.dstack([np.full((H, W, 3), .08, "f4"), shade]), 2.5), (np.dstack([np.clip(rgb, 0, 1), soft * .93]), 3)):
        m.ax.imshow(a, extent=(x0, x1, y0, y1), zorder=z, aspect="auto", interpolation="antialiased").set_clip_path(m.clip)
    m.ax.set_xlim(x0, x1); m.ax.set_ylim(y0, y1)


def wind_lines(m, slp):
    """Pressure lines every 4 mb with arrowheads pointing the way the wind blows along them: low pressure on the left."""
    x0, y0, x1, y1 = m.ext; nx, ny = 520, int(520 * (y1 - y0) / (x1 - x0)); u = (x1 - x0) / 5.95e6; d = (x1 - x0) / nx
    X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)); lon, lat = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True).transform(X, Y)
    P = gaussian_filter(map_coordinates(slp, [(90 - lat) * 4, (lon % 360) * 4], order=1, mode="nearest"), 1.1e5 / d); gy, gx = np.gradient(P)
    cs = m.ax.contour(X, Y, P, levels=np.arange(920, 1084, 4), colors="none"); ink = "#15181c"; taken = []
    halo = [pe.withStroke(linewidth=3.4, foreground="white", alpha=.75)]
    for lev, path in zip(cs.levels, cs.get_paths()):
        for p in path.to_polygons(closed_only=False):
            p = np.asarray(p); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            if s[-1] < 5e5 * u:                                # skip tiny rings over the mountains
                continue
            i = len(p) // 2; t = p[min(i + 2, len(p) - 1)] - p[i - 2]; j, k = int((p[i, 1] - y0) / (y1 - y0) * (ny - 1)), int((p[i, 0] - x0) / (x1 - x0) * (nx - 1))
            if -t[1] * gx[j, k] + t[0] * gy[j, k] > 0:         # pressure rises to the left: turn the line around
                p = p[::-1]; s = s[-1] - s[::-1]
            m.ax.plot(*p.T, color=ink, lw=1.5, zorder=7, path_effects=halo, solid_capstyle="round")
            at = lambda q: np.array([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]); n = max(int(s[-1] // (7.5e5 * u)), 1); h = 5.6e4 * u
            for q in (np.arange(n) + .5) * s[-1] / n:
                a, b = at(max(q - h, 0)), at(min(q + h * .4, s[-1])); v = (b - a) / (np.hypot(*(b - a)) or 1); w = np.array([-v[1], v[0]])
                m.ax.add_patch(plt.Polygon([b + v * h * .5, b - v * h * .75 + w * h * .52, b - v * h * .4, b - v * h * .75 - w * h * .52], facecolor=ink, edgecolor="white", lw=.7, zorder=8))
            for q in (np.arange(max(int(s[-1] // (2.6e6 * u)), 1)) + .5) * 2.6e6 * u if s[-1] > 1.3e6 * u else []:
                q = min(q + (s[-1] / n) / 2 if n % 2 else q, s[-1] * .97); c = at(q)
                if x0 + 1.2e5 * u < c[0] < x1 - 1.2e5 * u and y0 + 8e4 * u < c[1] < y1 - 8e4 * u and all(np.hypot(*(c - e)) > 3e5 * u for e in taken):
                    taken.append(c); m.numbers = getattr(m, "numbers", []) + [(c, m.ax.text(*c, f"{lev:.0f}", fontsize=10, weight="bold", color=ink, ha="center", va="center", path_effects=[pe.withStroke(linewidth=4, foreground="white")], zorder=18))]
    m.ax.set_xlim(x0, x1); m.ax.set_ylim(y0, y1)


def layers(m):
    """Offsets (right, down) that build one raised shape: soft shadow, then the side, then the face."""
    u = (m.ext[2] - m.ext[0]) / 5.95e6
    return [(3.0e4 * u, 3.2e4 * u, "shadow")] + [(k * 2.6e3 * u, k * 2.8e3 * u, "side") for k in range(6, 0, -1)] + [(0, 0, "face")]


def raised_shape(m, X, Y, z, color, dz):
    """Raise the area where z is above .2. Its outline is traced once and reused: tracing it per layer needs several GB."""
    cs = m.ax.contourf(X, Y, z, levels=[.2, 2], colors="none"); paths = [p for p in cs.get_paths() if len(p.vertices)]; cs.remove(); del cs
    for dx, dy, part in layers(m):
        c, a, o = {"shadow": ("black", .16, 9), "side": (dark(color), 1, 10), "face": (color, 1, 11)}[part]
        for p in paths:
            m.ax.add_patch(PathPatch(p, transform=Affine2D().translate(dx, -dy) + m.ax.transData, facecolor=c, edgecolor="none", alpha=a, zorder=o + dz))


def letter(m, ch, x, y):
    """Raised H or L."""
    m.letters = getattr(m, "letters", []) + [(x, y)]
    tp = TextPath((0, 0), ch, size=1, prop=FontProperties(family="Inter", weight=900)); b = tp.get_extents(); u = (m.ext[2] - m.ext[0]) / 5.95e6; size = 1.95e5 * u / b.height
    top, mid, side = ("#7dbcff", "#1554d6", "#06225f") if ch == "H" else ("#ff8a80", "#d8140f", "#5e0503")
    at = lambda ox, oy: Affine2D().translate(-b.x0 - b.width / 2, -b.y0 - b.height / 2).scale(size).translate(x + ox, y + oy) + m.ax.transData
    m.ax.add_patch(PathPatch(tp, transform=at(2.6e4 * u, -2.9e4 * u), facecolor="black", edgecolor="black", lw=6, alpha=.2, zorder=19))
    for k in range(9, 0, -1):
        m.ax.add_patch(PathPatch(tp, transform=at(k * 1.8e3 * u, -k * 1.8e3 * u), facecolor=side, edgecolor=side, lw=1, zorder=20))
    m.ax.add_patch(PathPatch(tp, transform=at(0, 0), facecolor=mid, edgecolor="white", lw=1.5, zorder=21))
    w, h = b.width * size / 2, b.height * size / 2
    im = m.ax.imshow(np.linspace(0, 1, 64)[:, None], extent=(x - w, x + w, y - h, y + h), cmap=LinearSegmentedColormap.from_list("f", [top, mid, mid]), aspect="auto", zorder=22, origin="upper")
    im.set_clip_path(tp, at(0, 0)); m.ax.set_xlim(m.ext[0], m.ext[2]); m.ax.set_ylim(m.ext[1], m.ext[3])


def clear_numbers(m):
    """Hide any pressure number that an H or L would partly cover."""
    u = (m.ext[2] - m.ext[0]) / 5.95e6
    for c, t in getattr(m, "numbers", []):
        if any(abs(c[0] - x) < 2.1e5 * u and abs(c[1] - y) < 1.8e5 * u for x, y in getattr(m, "letters", [])):
            t.set_visible(False)


def legend(m, hour, fronts, lines=False):
    f, x, y = m.fig, .785, .79; tf = f.transFigure
    head = lambda s, y: f.text(x, y, s, fontsize=14.5, weight="bold", color=NAVY, va="top")
    head(f"Precipitation at {hour}", y); y -= .062
    for name, cols in (("Rain", RAIN), ("Snow", SNOW[:5]), ("Ice or wintry mix", MIX[:4])):
        f.text(x, y, name, fontsize=12.5, color=INK, va="center"); y -= .031
        f.patches.append(Rectangle((x + .0015, y - .0145), .15, .023, transform=tf, facecolor="black", alpha=.22))
        for i, c in enumerate(cols): f.patches.append(Rectangle((x + i * .15 / len(cols), y - .0115), .15 / len(cols) + .0003, .023, transform=tf, facecolor=c, lw=0))
        y -= .042
    f.text(x, y + .012, "Light", fontsize=11, color="#5a6b80", va="center"); f.text(x + .15, y + .012, "Heavy", fontsize=11, color="#5a6b80", va="center", ha="right"); y -= .035
    head(f"Fronts at {hour}", y); y -= .055
    for lab, c, style in fronts:
        ls = "-" if style == "line" else (0, (3, 1.6))
        for dy, col, w in ((-.0035, dark(c), 4), (0, c, 4)): f.add_artist(plt.Line2D([x, x + .024], [y + dy, y + dy], lw=w, ls=ls, color=col, transform=tf))
        f.text(x + .034, y, lab, fontsize=12.5, color=INK, va="center"); y -= .037
    if lines:
        f.add_artist(plt.Line2D([x, x + .018], [y, y], lw=1.8, color="#15181c", transform=tf)); f.add_artist(plt.Line2D([x + .02], [y], marker=">", ms=9, color="#15181c", mew=0, transform=tf))
        f.text(x + .034, y, "Pressure (mb) and flow", fontsize=12.5, color=INK, va="center")
