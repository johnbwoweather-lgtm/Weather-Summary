import urllib.request as u
for url in ("https://www.weather.gov/images/erh/gis/CONUS_Snow.png","https://www.weather.gov/images/erh/gis/CONUS_Ice.png","https://www.nohrsc.noaa.gov/snowfall/data/202612/sfav2_CONUS_24h_2026121712.png","https://www.nohrsc.noaa.gov/snow_model/images/full/National/nsm_depth/202612/nsm_depth_2026121705_National.jpg"):
    for h in ({}, {"Referer":"https://bwoweather.com/"}):
        try:
            r=u.urlopen(u.Request(url,headers={"User-Agent":"Mozilla/5.0 (BWO site check)",**h}),timeout=40); d=r.read(); print("DIAG",url[-45:],bool(h),r.status,r.headers.get("Content-Type"),len(d),r.headers.get("Last-Modified"),r.headers.get("Cross-Origin-Resource-Policy"),r.geturl()[:90])
        except Exception as e: print("DIAG",url[-45:],bool(h),e)
import os,re
os.makedirs("out/_ref",exist_ok=True)
def g(x):
    return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=40).read()
for n in ("medr/9khwbg_conus.gif","medr/9lhwbg_conus.gif","medr/9mhwbg_conus.gif","basicwx/98fwbg.gif"):
    try: d=g("https://www.wpc.ncep.noaa.gov/"+n); open("out/_ref/"+n.split("/")[-1],"wb").write(d); print("DIAG got",n,len(d))
    except Exception as e: print("DIAG",n,e)
for p in ("https://www.wpc.ncep.noaa.gov/kml/kmlproducts.php","https://www.wpc.ncep.noaa.gov/medr/medr.shtml","https://www.wpc.ncep.noaa.gov/html/fntcodes2.shtml","https://www.wpc.ncep.noaa.gov/basicwx/day0-7loop.html"):
    try:
        h=g(p).decode("utf8","replace"); L=sorted(set(re.findall(r'(?:href|src)="([^"]+)"',h))); print("DIAG",p,len(h),[x for x in L if re.search(r"kml|kmz|shp|zip|tar|cod|medr|front|epd|pre",x,re.I)][:60])
    except Exception as e: print("DIAG",p,e)
for p in ("PREEPD","CODSRP","CODSUS"):
    for x in (f"https://tgftp.nws.noaa.gov/data/raw/fs/fsus02.kwbc.cod.srp.txt",f"https://forecast.weather.gov/product.php?site=NWS&issuedby={p[3:]}&product={p[:3]}&format=txt&version=1&glossary=0"):
        try: h=g(x).decode("utf8","replace"); m=re.search(r"<pre[^>]*>(.*?)</pre>",h,re.S); print("DIAG",p,x[-60:],repr((m.group(1) if m else h)[:700]))
        except Exception as e: print("DIAG",p,x[-60:],e)
def ls(p,depth=0):
    try:
        h=g(p).decode("utf8","replace"); L=[x for x in dict.fromkeys(re.findall(r'href="([^"?]+)"',h)) if not x.startswith(("/","http",".."))]
        print("DIAG ls",p,len(L),L[:25],L[-12:] if len(L)>25 else "")
        if depth:
            for x in L:
                if x.endswith("/") and re.search("front|medr|med|fcst|sfc|fop|37|epd",x,re.I): ls(p+x,depth-1)
    except Exception as e: print("DIAG ls",p,e)
ls("https://ftp-wpc.ncep.noaa.gov/shapefiles/",2); ls("https://ftp.wpc.ncep.noaa.gov/shapefiles/",0)
