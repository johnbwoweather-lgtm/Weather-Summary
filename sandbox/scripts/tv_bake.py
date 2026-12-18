"""One-time: bake the satellite base map and border lines for the TV-style maps (tv.py). Not part of the daily run.

  python tv_bake.py BMNG.jpg SHADEDRELIEF.jpg LAKES.geojson PROVINCES.geojson
NASA Blue Marble (bmng.jpg) and shadedrelief.jpg ship in the basemap-data package; lakes and provinces are
Natural Earth 50m. All are public domain."""
import json, os, sys
import cv2, numpy as np
from pyproj import Transformer
from shapely.geometry import shape, box
from basemap import HERE, NA_LAND, _topo, project
from tv import EXT, W, H

x0, y0, x1, y1 = EXT; view = box(*EXT).buffer(2e5)
X, Y = np.meshgrid(x0 + (np.arange(W) + .5) / W * (x1 - x0), y1 - (np.arange(H) + .5) / H * (y1 - y0))
lon, lat = Transformer.from_crs(5070, 4326, always_xy=True).transform(X, Y)


def warp(f):
    im = cv2.imread(f); h, w = im.shape[:2]
    return cv2.remap(im, ((lon + 180) / 360 * w - .5).astype("f4"), ((90 - lat) / 180 * h - .5).astype("f4"), cv2.INTER_CUBIC).astype("f4") / 255


def rings(geoms):
    for g in geoms:
        for p in getattr(g, "geoms", [g]):
            if p.geom_type == "Polygon" and not p.is_empty:
                yield [np.asarray(r.coords)[:, :2] for r in (p.exterior, *p.interiors)]
            elif p.geom_type == "LineString" and not p.is_empty:
                yield [np.asarray(p.coords)[:, :2]]


S = 4                                                        # supersampling by fixed-point coordinates
px = lambda c: np.round(np.column_stack([(c[:, 0] - x0) / (x1 - x0) * W, (y1 - c[:, 1]) / (y1 - y0) * H]) * 2 ** S).astype("i4")
near = lambda gs: [g for g in (project(g) for g in gs) if g.intersects(view)]
clip = box(-170, 5, -40, 75)
land = near([g.intersection(clip) for _, g in _topo("countries", "countries-50m.json", NA_LAND + ["044", "136"])])
states = near([g for _, g in _topo("states")])
lakes = near([shape(f["geometry"]) for f in json.load(open(sys.argv[3]))["features"] if f["properties"].get("scalerank", 9) <= 2 and shape(f["geometry"]).intersects(box(-130, 15, -55, 55))])
prov = near([shape(f["geometry"]) for f in json.load(open(sys.argv[4]))["features"] if f["properties"].get("adm0_a3") in ("CAN", "MEX") and shape(f["geometry"]).intersects(box(-135, 15, -55, 60))])

mask = np.zeros((H, W), "u1")
for r in rings(land + states): cv2.fillPoly(mask, [px(c) for c in r], 255, cv2.LINE_AA, S)
for r in rings(lakes): cv2.fillPoly(mask, [px(c) for c in r], 0, cv2.LINE_AA, S)

bm, rel = warp(sys.argv[1]), warp(sys.argv[2]).mean(2)
shade = rel - cv2.GaussianBlur(rel, (0, 0), 14)                # hillshade only, without the relief map's own colors
ground = np.clip(bm, 0, 1) ** .72 * 1.12
ground = ground * np.clip(1 + shade * 2.6, .45, 1.6)[..., None]
grey = ground.mean(2, keepdims=True); ground = grey + (ground - grey) * 1.12
deep = cv2.GaussianBlur(bm, (0, 0), 5)[..., 0:1]               # shallow water is lighter in Blue Marble
sea = np.array([.40, .235, .09], "f4") + np.clip(deep, 0, .55) * np.array([.50, .46, .24], "f4")
lake = np.zeros((H, W), "u1")
for r in rings(lakes): cv2.fillPoly(lake, [px(c) for c in r], 255, cv2.LINE_AA, S)
lk = lake[..., None].astype("f4") / 255; sea = sea * (1 - lk) + np.array([.60, .42, .21], "f4") * lk
m = mask[..., None].astype("f4") / 255
glow = cv2.GaussianBlur(mask, (0, 0), 9)[..., None].astype("f4") / 255
out = ground * m + (sea + glow * (1 - m) * .10) * (1 - m)
cv2.imwrite(f"{HERE}/data/tv_base.jpg", np.clip(out * 255, 0, 255).astype("u1"), [cv2.IMWRITE_JPEG_QUALITY, 92])

# border lines on their own layer, so they sit on top of rain and snow
a = np.zeros((H, W), "u1"); k = np.zeros((H, W), "u1")
def lines(dst, gs, w, v, closed=True):
    for r in rings(gs): cv2.polylines(dst, [px(c) for c in r], closed, v, w, cv2.LINE_AA, S)
lines(k, land + lakes + states, 4, 150)
lines(a, prov, 1, 120, False); lines(a, states, 2, 235)
coast = np.zeros((H, W), "u1"); lines(coast, land + lakes, 2, 255)
white, dark = a.astype("f4") / 255, np.maximum(cv2.GaussianBlur(k, (0, 0), 1.4).astype("f4") / 255 * .6, coast.astype("f4") / 255 * .75)
al = white + dark * (1 - white)
rgba = np.dstack([np.where(al > 0, 255 * white / np.maximum(al, 1e-6), 0)] * 3 + [al * 255]).astype("u1")
cv2.imwrite(f"{HERE}/data/tv_lines.png", rgba)
cv2.imwrite(f"{HERE}/data/tv_land.png", cv2.resize(mask, (W // 4, H // 4), interpolation=cv2.INTER_AREA))
