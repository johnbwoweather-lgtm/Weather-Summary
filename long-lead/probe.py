"""Temporary: compare server values with the saved numbers."""
import json, numpy as np, netCDF4
B = "http://thredds.northwestknowledge.net:8080/thredds/dodsC/NWCSC_INTEGRATED_SCENARIOS_ALL_CLIMATE/bcsd-nmme/monthlyForecasts/bcsd_nmme_metdata_%s_forecast_1monthAverage.nc"
M = ["NCAR", "NCAR_CESM1", "GEM5.2_NEMO", "CanESM5", "CFSv2", "ENSMEAN"]
D = json.load(open("long-lead/outlooks.json"))
ds = {m: netCDF4.Dataset(B % m) for m in M}
d = ds["CFSv2"]; print(d)
for v in d.variables.values(): print(v)
la, lo = d["lat"][:], d["lon"][:]; print("lat", la[:2], la[-2:], "lon", lo[:2], lo[-2:])
for m in M: print(m, "time", ds[m]["time"][:], ds[m]["time"].units)
for n in ("Hebbronville, TX", "Seattle (Tukwila), WA", "SE Colorado CD1", "Osage County, OK"):
    t = next(t for t in D["towns"] if t["name"] == n)
    i, j = int(abs(la - t["lat"]).argmin()), int(abs(lo - t["lon"]).argmin())
    print("#####", n, i, j)
    for k in ("temp_mean", "temp_low", "temp_high", "pcp_mean", "pcp_low", "pcp_high"): print("  saved", k, np.round(t[k], 3))
    for m in M:
        for v in d.variables:
            if v not in ("lat", "lon", "time"): print("  ", m, v, np.round(np.ma.filled(ds[m][v][i, j, :], np.nan).astype(float), 4))
