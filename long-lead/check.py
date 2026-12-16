import json, numpy as np
a = {t["name"]: t for t in json.load(open("data.json"))["towns"]}; d = json.load(open("long-lead/check_saved.json"))
for t in d["towns"]:
    print("CHECK", t["name"], {k: round(float(np.abs(np.subtract(a[t["name"]][k], t[k])).max()), 3) for k in t if k[:4] in ("temp", "pcp_")})
