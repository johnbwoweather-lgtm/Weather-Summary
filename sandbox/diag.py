import re,urllib.request as u
def g(x):
    try: return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=60).read()
    except Exception as e: return str(e).encode()
W="https://www.wpc.ncep.noaa.gov/"
t=g(W+"basicwx/coded_srp.txt").decode("utf8","replace"); print("DIAG times",len(t),re.findall(r"VALID (\d+)Z",t)); i=t.find("VALID",t.find("VALID")+9); print("DIAG",repr(t[i:i+1500])); print("DIAG tail",repr(t[-900:]))
for p in ("medr/coded_mrp.txt","basicwx/coded_mrp.txt","medr/coded_epd.txt","basicwx/coded_epd.txt","medr/coded_srp.txt","medr/coded_fronts.txt"): print("DIAG",p,g(W+p)[:160])
for p in ("medr/medrbody.html","kml/kmlproducts_bck.php","medr/display/medrt.html"):
    h=g(W+p).decode("utf8","replace"); L=sorted(set(re.findall(r'(?:href|src|value)="?([^" >]+)',h))); print("DIAG",p,len(h),[x for x in L if re.search(r"kml|kmz|shp|zip|txt|cod|grb|medr",x,re.I)][:50])
