"""Temporary: check every location, and find how area averages were made."""
import json, re, numpy as np, netCDF4
from matplotlib.path import Path
B = "http://thredds.northwestknowledge.net:8080/thredds/dodsC/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/bcsd-nmme/monthlyForecasts/bcsd_nmme_metdata_%s_forecast_1monthAverage.nc"
M = ["NCAR", "NCAR_CESM1", "GEM5.2_NEMO", "CanESM5", "CFSv2", "ENSMEAN"]
D = json.load(open("long-lead/outlooks.json")); C = json.load(open("long-lead/counties.json"))
ds = {m: netCDF4.Dataset(B % m) for m in M}
la, lo = np.array(ds["CFSv2"]["lat"][:]), np.array(ds["CFSv2"]["lon"][:])
K = ("temp_mean", "temp_low", "temp_high", "pcp_mean", "pcp_low", "pcp_high")
def stats(T, P):
    return dict(zip(K, (T[5], T[:5].min(0), T[:5].max(0), P[5], P[:5].min(0), P[:5].max(0))))
def diff(t, T, P): 
    s = stats(T, P); return " ".join(f"{k}:{np.abs(s[k]-np.array(t[k])).max():.3f}" for k in K)
for t in D["towns"]:
    if "area" not in t:
        i, j = abs(la - t["lat"]).argmin(), abs(lo - t["lon"]).argmin()
        g = lambda v: np.array([np.ma.filled(ds[m][v][i, j, :], np.nan) for m in M], float)
        print(t["name"], diff(t, g("tmp2m_anom"), g("prate_anom"))); continue
    r = re.search(r"\(([\d.]+)–([\d.]+)°N, ([\d.]+)–([\d.]+)°W", t["area"])
    if r: s, n, e, w = map(float, r.groups()); w, e = -w, -e; poly = None
    else:
        c = C[t["name"]]["coordinates"]; poly = [Path(p[0]) for p in (c if C[t["name"]]["type"] == "MultiPolygon" else [c])]
        v = np.vstack([p.vertices for p in poly]); w, s = v.min(0); e, n = v.max(0)
    I, J = np.where((la >= s) & (la <= n))[0], np.where((lo >= w) & (lo <= e))[0]
    sl = np.s_[I[0]:I[-1] + 1, J[0]:J[-1] + 1, :]
    X, Y = np.meshgrid(lo[J], la[I]); mask = np.ones(X.shape, bool)
    if poly: mask = np.any([p.contains_points(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape) for p in poly], 0)
    wt = np.cos(np.radians(Y))[mask][:, None]
    g = lambda v: np.array([np.ma.filled(ds[m][v][sl], np.nan)[mask] for m in M], float)
    T, P, A, Q = g("tmp2m_anom"), g("prate_anom"), g("prate_anom_inches"), g("prate")
    mean = lambda Z: np.nanmean(Z, 1); wm = lambda Z: np.nansum(Z * wt, 1) / np.nansum(wt * ~np.isnan(Z), 1)
    print("AREA", t["name"], mask.sum())
    print("   plain     ", diff(t, mean(T), mean(P)))
    print("   weighted  ", diff(t, wm(T), wm(P)))
    print("   sum ratio ", diff(t, mean(T), 100 * mean(Q) / mean(Q - A)))
    print("   w ratio   ", diff(t, wm(T), 100 * wm(Q) / wm(Q - A)))
