import re,urllib.request as u,datetime as dt
def g(x,r=None):
    try: return u.urlopen(u.Request(x,headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)",**({"Range":r} if r else {})}),timeout=60).read()
    except Exception as e: return ("ERR "+str(e)).encode()
h=g("https://ftp-wpc.ncep.noaa.gov/5km_qpf/").decode("utf8","replace"); L=re.findall(r'href="([^"?/]+)"',h)
runs=sorted({m.group(1) for x in L if (m:=re.match(r"p06m_(\d{10})",x))}); print("DIAG qpf",len(L),runs[-6:])
for r in runs[-3:]:
    for p in ("p06m","p24m","p48m","p120m","p168m"): print("DIAG",p,r,sorted(int(m.group(1)) for x in L if (m:=re.match(p+"_"+r+r"f(\d+)\.grb$",x))))
now=dt.datetime.now(dt.timezone.utc)
for back in range(1,20):
    t=now-dt.timedelta(hours=back)
    if t.hour not in (0,1,6,7,12,13,18,19): continue
    b=f"https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{t:%Y%m%d}/{t:%H}/core/blend.t{t:%H}z.core.f"
    for f in (24,72,168,174):
        i=g(b+f"{f:03d}.co.grib2.idx").decode(); s=[x for x in i.splitlines() if ":ASNOW:" in x]; print("DIAG nbm",t.strftime("%d/%H"),f,len(i.splitlines()),s[:8] or i[:60])
    if len(s): break
