import sys,json,re;sys.path.insert(0,'sandbox/scripts')
import numpy as np, eccodes as ec, bwo_map as b
def t(f):
    try: f()
    except Exception as e: print("DIAG ERR",type(e).__name__,str(e)[:200])
def a():
    for u in("https://www.nohrsc.noaa.gov/snowfall/data/202612/","https://www.nohrsc.noaa.gov/snowfall/","https://www.nohrsc.noaa.gov/snowfall_v2/"):
        try:
            h=b.get(u).decode("utf8","replace"); l=re.findall(r'href="([^"]+)"|src="([^"]+)"',h); l=[x or y for x,y in l]; print("DIAG",u,len(l),[x for x in l if "sfav" in x or "data" in x or "grb" in x or "nc" in x][-16:])
        except Exception as e: print("DIAG",u,e)
def c(): print("DIAG",[(l["id"],l["name"]) for l in json.loads(b.get(f"{b.V}/outlooks/natl_fcst_wx_chart/MapServer?f=json"))["layers"]])
def d():
    open("i.bin","wb").write(b.get(b.NDFD+"ds.iceaccum.bin")); fh=open("i.bin","rb")
    while (g:=ec.codes_grib_new_from_file(fh)) is not None:
        v=ec.codes_get_array(g,"values"); v=v[v!=ec.codes_get(g,"missingValue")]; print("DIAG ice",ec.codes_get(g,"parameterUnits",str),ec.codes_get(g,"stepRange",str),ec.codes_get(g,"forecastTime"),"max",v.max(),"p99.9",np.percentile(v,99.9),"n>.0127",(v>.0127).sum(),"n>.05",(v>.05).sum())
def e():
    f=b.layer(f"{b.EV}/water/riv_gauges/MapServer",15,"x"); from collections import Counter; print("DIAG riv15",len(f),Counter(x["properties"].get("status") for x in f), {k:v for k,v in f[0]["properties"].items()})
for f in(a,c,d,e): t(f)
