"""Blue Water Outlook seasonal outlook graphic for one town (16:9).

Usage: python3 render_seasonal.py seasonal.json [outdir]
Renders one PNG per town listed in the JSON.
"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.colors import LinearSegmentedColormap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from logo import draw_logo

for f in font_manager.findSystemFonts():
    if "Inter" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]

TEAL, TEAL_EDGE, NAVY = "#0a8fa8", "#05566a", "#0b2e5c"
WARM, COOL = "#d9532b", "#2f7fd1"
WET, DRY = "#2e9e5b", "#b07a2a"
INK, MUTED, GRID = "#1f2d3d", "#5a6b80", "#dbe4ee"


def panel(fig, rect, title, sub, months, mean, low, high, kind):
    # card
    x, y, w, h = rect
    fig.patches.append(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.012",
                                      transform=fig.transFigure, facecolor="white", edgecolor="#bcd2ea", lw=1.2, zorder=1))
    fig.text(x + 0.02, y + h - 0.035, title, fontsize=17, weight="heavy", color=NAVY, va="top")
    fig.text(x + 0.02, y + h - 0.085, sub, fontsize=10.5, color=MUTED, va="top")
    ax = fig.add_axes([x + 0.065, y + 0.09, w - 0.09, h - 0.24])
    ax.set_zorder(3)
    xs = np.arange(len(months))
    mean, low, high = map(np.array, (mean, low, high))
    base = 0 if kind == "temp" else 100
    colors = [(WARM if v >= 0 else COOL) if kind == "temp" else (WET if v >= 100 else DRY) for v in mean]
    # range whiskers (model spread)
    for i in xs:
        ax.add_patch(Rectangle((i - 0.36, low[i]), 0.72, high[i] - low[i], facecolor="#e8eef5",
                               edgecolor="none", zorder=1))
    # bars from baseline
    ax.bar(xs, mean - base, bottom=base, width=0.46, color=colors, zorder=3, edgecolor="white", linewidth=1)
    ax.axhline(base, color=INK, lw=1.4, zorder=4)
    for i, v in enumerate(mean):
        if kind == "temp":
            lab = f"{v:+.1f}°"
        else:
            lab = f"{v:.0f}%"
        above = v >= base
        off = 0.12 if kind == "temp" else 2.5
        ax.text(i, v + off if above else v - off, lab, ha="center", va="bottom" if above else "top",
                fontsize=12.5, weight="heavy", color=colors[i], zorder=5,
                path_effects=[__import__("matplotlib.patheffects").patheffects.withStroke(linewidth=3.5, foreground="white")])
    ax.set_xticks(xs, months)
    ax.tick_params(axis="x", labelsize=12.5, length=0, pad=8, colors=INK)
    ax.tick_params(axis="y", labelsize=10.5, colors=MUTED, length=0)
    if kind == "temp":
        lim = max(abs(low.min()), abs(high.max())) + 1.0
        lim = np.ceil(lim)
        ax.set_ylim(-lim, lim)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:+.0f}°F" if v else "Normal"))
    else:
        ax.set_ylim(0, max(180, np.ceil((high.max() + 20) / 20) * 20))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlim(-0.6, len(months) - 0.4)
    # legend
    lx = x + 0.02
    ly = y + 0.035
    items = [(WARM, "Warmer than normal"), (COOL, "Cooler than normal")] if kind == "temp" else \
            [(WET, "Wetter than normal"), (DRY, "Drier than normal")]
    for c, t in items:
        fig.patches.append(Rectangle((lx, ly - 0.008), 0.014, 0.022, transform=fig.transFigure, facecolor=c, edgecolor="none"))
        fig.text(lx + 0.02, ly + 0.003, t, fontsize=10, color=INK, va="center")
        lx += 0.13
    fig.patches.append(Rectangle((lx, ly - 0.008), 0.03, 0.022, transform=fig.transFigure, facecolor="#e8eef5", edgecolor="none"))
    fig.text(lx + 0.036, ly + 0.003, "Range of 5 forecast models", fontsize=10, color=INK, va="center")


def render(data, town, out):
    W, H = 16, 9
    fig = plt.figure(figsize=(W, H), dpi=150)
    bg = fig.add_axes([0, 0, 1, 1]); bg.axis("off")
    grad = np.linspace(0, 1, 256).reshape(-1, 1)
    bg.imshow(grad, aspect="auto", cmap=LinearSegmentedColormap.from_list("g", ["#5a8bc0", "#8fbbe6"]), extent=[0, 1, 0, 1])
    bg.set_xlim(0, 1); bg.set_ylim(0, 1)
    # title box sized to text
    t = fig.text(0.022, 0.937, f"SEASONAL OUTLOOK – {town['name'].upper()}", fontsize=26, weight="heavy",
                 style="italic", color="white", va="center", zorder=5)
    fig.canvas.draw()
    bb = t.get_window_extent(); fw = fig.bbox.width
    pad = 0.022 - 0.004
    fig.patches.append(Rectangle((0.004, 0.897), bb.x1 / fw + pad - 0.004, 0.08, transform=fig.transFigure,
                                 facecolor=TEAL, edgecolor=TEAL_EDGE, linewidth=3.5, zorder=1))
    # logo + period
    fig.patches.append(FancyBboxPatch((0.8, 0.94), 0.185, 0.04, boxstyle="round,pad=0,rounding_size=0.008",
                                      transform=fig.transFigure, facecolor="white", edgecolor="none"))
    draw_logo(fig, [0.809, 0.947, 0.167, 0.026])
    fig.text(0.985, 0.913, data["year_label"].upper(), fontsize=15, weight="heavy", color="white", ha="right", va="center")
    fig.text(0.985, 0.887, town.get("area") or f"{town['lat']:.4f}° N, {abs(town['lon']):.4f}° W", fontsize=9.5,
             color="#eef4fb", ha="right", va="center")
    m = data["months"]
    panel(fig, [0.015, 0.075, 0.48, 0.78], "Temperature Departure from Normal",
          "Monthly mean temperature vs. 1991–2020 average (°F)", m,
          town["temp_mean"], town["temp_low"], town["temp_high"], "temp")
    panel(fig, [0.505, 0.075, 0.48, 0.78], "Precipitation Percent of Normal",
          "Monthly precipitation vs. 1991–2020 average (100% = normal)", m,
          town["pcp_mean"], town["pcp_low"], town["pcp_high"], "pcp")
    # footer bar
    fig.patches.append(Rectangle((0, 0), 1, 0.05, transform=fig.transFigure, facecolor=NAVY))
    fig.patches.append(Rectangle((0, 0), 0.165, 0.05, transform=fig.transFigure, facecolor=TEAL))
    fig.text(0.0825, 0.025, "7-MONTH OUTLOOK", fontsize=10, weight="heavy", color="white", ha="center", va="center")
    fig.text(0.177, 0.025, "Bars: 5-model mean forecast (NMME, downscaled)  •  Shading: range of models  •  "
             f"Source: Climate Toolbox Seasonal Forecast Graphs  •  {data['issued']}",
             fontsize=9.2, weight="bold", color="#e6eefb", va="center")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print("wrote", out)


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    outdir = sys.argv[2] if len(sys.argv) > 2 else "."
    for town in data["towns"]:
        render(data, town, os.path.join(outdir, town["file"]))
