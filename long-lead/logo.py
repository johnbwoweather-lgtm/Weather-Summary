"""Blue Water Outlook wordmark: wide-tracked caps, navy 'BLUE WATER', teal 'OUTLOOK' with a globe 'O'.

draw_logo(fig, rect) draws the logo fitted inside rect=[left, bottom, width, height] (figure fraction).
"""
import numpy as np
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from matplotlib.patches import PathPatch, Circle
from matplotlib.colors import LinearSegmentedColormap

NAVY, TEAL = "#0d4280", "#009fbf"
FP = FontProperties(family="Inter", weight="heavy")


def draw_logo(fig, rect, zorder=6):
    ax = fig.add_axes(rect); ax.axis("off"); ax.set_zorder(zorder)
    ax.patch.set_alpha(0)
    size = 100.0
    track = 0.16 * size
    cap = TextPath((0, 0), "H", size=size, prop=FP).get_extents().height
    items = []  # (kind, char, color)
    for ch in "BLUE WATER ":
        items.append(("c", ch, NAVY))
    items.append(("globe", "O", None))
    for ch in "UTLOOK":
        items.append(("c", ch, TEAL))
    x = 0.0
    globe_r = cap * 0.56
    for kind, ch, col in items:
        if kind == "globe":
            cx, cy = x + globe_r, cap / 2
            yy, xx = np.mgrid[-1:1:200j, -1:1:200j]
            d = np.sqrt((xx + 0.35) ** 2 + (yy - 0.35) ** 2)
            cmap = LinearSegmentedColormap.from_list("g", ["#c5f0fb", "#3fb6e0", "#0a6fbf", "#06407f"])
            im = ax.imshow(d, extent=[cx - globe_r, cx + globe_r, cy - globe_r, cy + globe_r], origin="lower",
                           cmap=cmap, vmin=0, vmax=1.7, zorder=2, interpolation="bilinear")
            clip = Circle((cx, cy), globe_r, transform=ax.transData)
            im.set_clip_path(clip)
            ax.add_patch(Circle((cx, cy), globe_r, facecolor="none", edgecolor="#06407f", linewidth=0.6, zorder=3))
            x += 2 * globe_r + track
            continue
        if ch == " ":
            x += size * 0.42
            continue
        tp = TextPath((0, 0), ch, size=size, prop=FP)
        ext = tp.get_extents()
        tp = TextPath((x - ext.x0, 0), ch, size=size, prop=FP)
        ax.add_patch(PathPatch(tp, facecolor=col, edgecolor="none", zorder=2))
        x += ext.width + track
    width = x - track
    # fit into the axes box, keep aspect, left-aligned and vertically centered
    fw, fh = fig.get_size_inches()
    box_w, box_h = rect[2] * fw, rect[3] * fh
    data_h = cap
    scale = min(box_w / width, box_h / data_h)
    vis_w, vis_h = box_w / scale, box_h / scale
    pad_y = (vis_h - data_h) / 2
    ax.set_xlim(0, vis_w)
    ax.set_ylim(-pad_y, data_h + pad_y)
    return ax
