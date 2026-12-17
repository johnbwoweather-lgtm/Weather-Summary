import sys,re;sys.path.insert(0,'sandbox/scripts')
import bwo_map as b
t=b.get(b.COD).decode(); print("DIAG",re.findall(r"[^\n]*VALID \d{6}Z",t)); i=t.find("211200Z"); print("DIAG",repr(t[i-30:i+900]))
for part in ("VP.001-003/","VP.004-007/"):
    _,o=b.read_grib(b.get(b.NDFD.replace("VP.001-003/",part)+"ds.pop12.bin")); print("DIAG pop",part,[f"{x[1]:%d/%H}" for x in o],o[0][0])
