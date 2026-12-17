import sys,json,os;sys.path.insert(0,'sandbox/scripts')
import numpy as np, eccodes as ec, bwo_map as b
from basemap import T
svc=f"{b.V}/outlooks/natl_fcst_wx_chart/MapServer"
for l in json.loads(b.get(svc+"?f=json"))["layers"]:
    if "Front" in l["name"] or "Highs" in l["name"]:
        fs=b.layer(svc,l["id"],"x"); print("DIAG",l["name"],[ (f["properties"]["popupconte"] or "")[:200] for f in fs[:2]])
        for f in fs if "Front" in l["name"] else []:
            g=f["geometry"]
            for c in [g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]:
                print("DIAG",f["properties"]["feat"],len(c),[[round(x,1) for x in p[:2]] for p in (c[0],c[len(c)//2],c[-1])])
print("DIAG usdm",{k:v for k,v in json.loads(b.get("https://droughtmonitor.unl.edu/data/json/usdm_current.json"))["features"][0]["properties"].items()})
for n in("ds.maxt.bin","ds.mint.bin","ds.snow.bin","ds.wgust.bin"):
    (lo,la),g=b.grids(n); print("DIAG",n,len(g),"run",g[0][0],"ends",[f"{x[1]:%d/%HZ}" for x in g][:20],"max",[round(float(np.nanmax(x[2])),3) for x in g][:12],"corner",lo[0,0],la[0,0],lo[-1,-1],la[-1,-1])
