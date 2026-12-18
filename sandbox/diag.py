import re,urllib.request as u,io,zipfile,subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","pyshp"])
def g(x):
    try: return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=60).read()
    except Exception as e: return str(e).encode()
for x in ("https://ftp.cpc.ncep.noaa.gov/GIS/us_tempprcpfcst/","https://ftp.cpc.ncep.noaa.gov/GIS/","https://www.cpc.ncep.noaa.gov/products/predictions/WK34/"):
    h=g(x).decode("utf8","replace"); print("DIAG",x,len(h),[y for y in re.findall(r'(?:href|src)="([^"?]+)"',h) if re.search("34|latest",y)][:60])
import shapefile
for n in ("wk34temp_latest.zip","wk34prcp_latest.zip"):
    d=g("https://ftp.cpc.ncep.noaa.gov/GIS/us_tempprcpfcst/"+n)
    try:
        z=zipfile.ZipFile(io.BytesIO(d)); N=z.namelist(); print("DIAG",n,len(d),N); s=[x for x in N if x.endswith(".shp")]
        for q in s:
            b=q[:-4]; r=shapefile.Reader(shp=io.BytesIO(z.read(q)),dbf=io.BytesIO(z.read(b+".dbf")),shx=io.BytesIO(z.read(b+".shx"))); print("DIAG",q,[f[0] for f in r.fields],[list(x) for x in r.records()][:14],r.bbox, z.read(b+".prj")[:160] if b+".prj" in N else "")
    except Exception as e: print("DIAG",n,d[:100],e)
