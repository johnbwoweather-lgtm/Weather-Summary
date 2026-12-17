import base64,urllib.request as u
for c in "jklm":
    r=u.urlopen(u.Request(f"https://www.wpc.ncep.noaa.gov/medr/9{c}hwbg_conus.gif",headers={"User-Agent":"BlueWaterOutlook-maps (john.bwoweather@gmail.com)"}),timeout=60); d=base64.b64encode(r.read()).decode(); print("DIAG LM",c,r.headers.get("Last-Modified"))
    for i in range(0,len(d),3000): print(f"B64{c}",d[i:i+3000])
