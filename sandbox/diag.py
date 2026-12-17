import sys,re;sys.path.insert(0,'sandbox/scripts')
import bwo_map as b
h=b.get("https://www.nohrsc.noaa.gov/snowfall/data/202612/").decode()
print("DIAG",sorted({re.sub(r"\\d{10}","#",x) for x in re.findall(r'sfav2[^"<> ]+',h)}), re.findall(r'sfav2[^"<> ]+_to_[^"<> ]+',h)[-4:])
