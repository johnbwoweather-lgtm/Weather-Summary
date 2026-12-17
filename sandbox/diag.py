import sys,re;sys.path.insert(0,'sandbox/scripts')
import urllib.request as u
def g(x):
    try: return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=60).read()
    except Exception as e: return str(e).encode()
for d in ("fs","as","fx","fu"):
    h=g(f"https://tgftp.nws.noaa.gov/data/raw/{d}/").decode("utf8","replace"); L=re.findall(r'href="([^"]*)"',h); print("DIAG",d,len(h),[x for x in L if re.search(r"cod|front",x)] , [x for x in L if re.search(r"kwbc|kwnh",x)][:60])
for x in ("SRP","SRD","EPD","MRD","MRP","ERP","LRP","XRP","SUS","HMT","NAM"):
    h=g(f"https://forecast.weather.gov/product.php?site=NWS&issuedby={x}&product=COD&format=txt&version=1&glossary=0").decode("utf8","replace"); m=re.search(r"<pre[^>]*>(.*?)</pre>",h,re.S); t=m.group(1) if m else ""; print("DIAG COD"+x,len(t),re.findall(r"[^\n]*VALID[^\n]*",t)[:12])
t=g("https://api.weather.gov/products/types/COD").decode("utf8","replace"); print("DIAG api",t[:200],re.findall(r'"wmoCollectiveId": "(\w+)"',t)[:40], sorted(set(re.findall(r'"issuingOffice": "(\w+)"',t))))
