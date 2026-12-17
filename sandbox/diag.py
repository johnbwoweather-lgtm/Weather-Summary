# one-time: build 1991-2020 monthly normal highs and lows from NOAA nClimGrid
import urllib.request as u, numpy as np, netCDF4 as nc, subprocess, os
out={}
for k in ("tmax","tmin"):
    u.urlretrieve(f"https://www.ncei.noaa.gov/data/nclimgrid-monthly/access/nclimgrid_{k}.nc",k+".nc"); ds=nc.Dataset(k+".nc"); v=ds.variables[k]
    t=nc.num2date(ds["time"][:],ds["time"].units,only_use_cftime_datetimes=True); la,lo=ds["lat"][:],ds["lon"][:]
    print("DIAG",k,os.path.getsize(k+".nc")//10**6,"MB",v.units,v.shape,la[0],la[-1],lo[0],lo[-1])
    months=[]
    for mo in range(1,13):
        i=[j for j,x in enumerate(t) if x.month==mo and 1991<=x.year<=2020]; assert len(i)==30
        a=np.mean([np.ma.filled(v[j].astype(float),np.nan) for j in i],axis=0)*9/5+32; a=a[:a.shape[0]//2*2,:a.shape[1]//2*2]
        with np.errstate(all="ignore"): a=np.nanmean(np.stack([a[0::2,0::2],a[1::2,0::2],a[0::2,1::2],a[1::2,1::2]]),axis=0)
        months.append(a)
    m=np.stack(months); print("DIAG Dec mean",np.nanmean(m[11]),"Jul mean",np.nanmean(m[6])); out[k]=np.where(np.isfinite(m),np.round(m*100),-32768).astype("int16"); ds.close()
la,lo=np.asarray(la,float),np.asarray(lo,float); d=la[1]-la[0]; e=lo[1]-lo[0]
np.savez_compressed("sandbox/scripts/data/normals.npz",**out,lat0=la[0]+d/2,lon0=lo[0]+e/2,dlat=2*d,dlon=2*e); print("DIAG size",os.path.getsize("sandbox/scripts/data/normals.npz"))
subprocess.run('rm -f tmax.nc tmin.nc; git add sandbox/scripts/data/normals.npz && git -c user.name="BWO Weather Bot" -c user.email="johnbwoweather-lgtm@users.noreply.github.com" commit -q -m "Add 1991-2020 normal highs and lows from NOAA nClimGrid" && git push -q origin HEAD:sandbox-maps-test',shell=True,check=True)
