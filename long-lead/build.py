"""Long Lead Outlooks: render the outlook images for one group, or all.

Usage: python long-lead/build.py <group|all> <outdir>
Uses the forecast numbers saved in outlooks.json (see its "issued" date).
"""
import json, os, sys
from render_seasonal import render

group, out = sys.argv[1].lower(), sys.argv[2]
data = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "outlooks.json")))
groups = [g for g in data["groups"] if group in ("all", g["label"].lower())]
if not groups:
    sys.exit(f"Unknown group: {group}")
want = {n for g in groups for n in g["towns"]}
os.makedirs(out, exist_ok=True)
towns = [t for t in data["towns"] if t["name"] in want]
for t in towns:
    render(data, t, os.path.join(out, t["file"]))
print(f"{len(towns)} images, data: {data['issued']}")
