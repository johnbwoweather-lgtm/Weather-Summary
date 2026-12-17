import re,urllib.request as u
def g(x):
    try: return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=60).read()
    except Exception as e: return str(e).encode()
for v in range(1,13):
    h=g(f"https://forecast.weather.gov/product.php?site=NWS&issuedby=SRP&product=COD&format=txt&version={v}&glossary=0").decode("utf8","replace"); m=re.search(r"<pre[^>]*>(.*?)</pre>",h,re.S); t=m.group(1) if m else ""; print("DIAG v",v,re.findall(r"\w{4}02 \w{4} \d{6}",t),re.findall(r"[^\n]*VALID[^\n]*",t)[:12])
for n in ("fxus03.kwnh.pmd.ep3","fxus04.kwnh.pmd.ep4","fxus05.kwnh.pmd.ep5"): print("DIAG",n,repr(g(f"https://tgftp.nws.noaa.gov/data/raw/fx/{n}.txt")[:350]))
h=g("https://ftp-wpc.ncep.noaa.gov/").decode("utf8","replace"); print("DIAG root",re.findall(r'href="([^"?]+)"',h)[:80])
for d in ("medr/","fronts/","fcst_fronts/","sfc_progs/","kml/","coded_fronts/"): h=g("https://ftp-wpc.ncep.noaa.gov/"+d).decode("utf8","replace"); print("DIAG",d,len(h),re.findall(r'href="([^"?]+)"',h)[-15:] or h[:80])
for x in ("https://www.wpc.ncep.noaa.gov/kml/medr/medr_latest.kml","https://www.wpc.ncep.noaa.gov/basicwx/coded_srp.txt","https://www.wpc.ncep.noaa.gov/medr/coded_medr.txt","https://www.wpc.ncep.noaa.gov/discussions/codsus","https://www.wpc.ncep.noaa.gov/discussions/codsrp","https://www.wpc.ncep.noaa.gov/discussions/codmed"): print("DIAG",x,g(x)[:200])
