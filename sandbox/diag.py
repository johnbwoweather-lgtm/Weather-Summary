import sys,re;sys.path.insert(0,'sandbox/scripts')
import numpy as np, urllib.request as u, bwo_map as b
for n in ("ds.maxt.bin","ds.mint.bin"):
    for p in ("VP.001-003/","VP.004-007/"):
        ll,o=b.read_grib(b.get(b.NDFD.replace("VP.001-003/",p)+n)); print("DIAG",n,p,[f"{x[1]:%d/%H}" for x in o],o[0][0],[int(np.isfinite(x[2]).sum()) for x in o],ll[0].shape)
def ls(x,k=""):
    try:
        h=u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps"}),timeout=60).read().decode("utf8","replace"); L=[y for y in re.findall(r'href="([^"?]+)"',h) if re.search(k,y)]; print("DIAG",x,len(L),L[-30:])
    except Exception as e: print("DIAG",x,e)
ls("https://ftp-wpc.ncep.noaa.gov/shapefiles/tanom/")
ls("https://www.ncei.noaa.gov/data/nclimgrid-monthly/access/"); ls("https://www.ncei.noaa.gov/data/normals-gridded/"); ls("https://www.ncei.noaa.gov/data/","norm|clim"); ls("https://www.ncei.noaa.gov/pub/data/normals/1991-2020/"); ls("https://www.ncei.noaa.gov/pub/data/normals/"); ls("https://www.ncei.noaa.gov/data/oceans/archive/arc0196/","245|248")
for x in ("tmax","tmin"):
    for url in (f"https://www.ncei.noaa.gov/thredds/fileServer/data-in-development/nclimgrid/{x}-1991_2020-monthly-normals-v1.0.nc",f"https://www.ncei.noaa.gov/pub/data/normals/1991-2020/gridded/{x}-1991_2020-monthly-normals-v1.0.nc",f"https://noaa-nclimgrid-daily-pds.s3.amazonaws.com/?prefix=normals&max-keys=30"):
        try: r=u.urlopen(url,timeout=60); print("DIAG",url,r.status,r.headers.get("Content-Length"),r.read(700) if "prefix" in url else "")
        except Exception as e: print("DIAG",url,e)
