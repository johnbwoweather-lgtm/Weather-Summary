# one-time: 1991-2020 average 500 mb heights, then a preview of the 12 frames (test branch only)
import urllib.request as u,numpy as np,netCDF4 as nc,subprocess,os
D="sandbox/scripts/data/z500_normal.npz"
for b in ("https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis/Dailies/pressure/hgt.day.ltm.1991-2020.nc","https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.derived/pressure/hgt.day.ltm.1991-2020.nc","https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.dailyavgs/pressure/hgt.day.ltm.1991-2020.nc"):
    try: u.urlretrieve(b,"z.nc"); print("DIAG got",b,os.path.getsize("z.nc")); break
    except Exception as e: print("DIAG",b,e)
d=nc.Dataset("z.nc"); lv=list(d["level"][:]); k=lv.index(500); z=np.asarray(d["hgt"][:,k],float); print("DIAG",z.shape,d["lat"][0],d["lat"][-1],d["lon"][0],z.min(),z.max())
f=np.fft.rfft(z[:365],axis=0); f[5:]=0; z=np.fft.irfft(f,365,axis=0)[::5]; np.savez_compressed(D,z=np.round(z).astype("int16")); print("DIAG",z.shape,os.path.getsize(D),"Dec 40N 100W",z[70,20,104])
print("DIAG run",subprocess.run("pip install -q pyshp; python sandbox/scripts/bwo_map.py all -o preview --only pattern",shell=True,capture_output=True,text=True).stdout)
subprocess.run('git add '+D+' preview && git -c user.name="BWO Weather Bot" -c user.email="johnbwoweather-lgtm@users.noreply.github.com" commit -q -m "Preview: 12-day pattern" && git push -q origin HEAD:sandbox-maps-test',shell=True)
