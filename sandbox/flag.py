"""Decide whether maps that couldn't be drawn should fail the run. Usage: flag.py NEW_DIR MOST_MISSING MAX_HOURS
Fails if more than MOST_MISSING maps failed, or if any failed map has no earlier copy from the past MAX_HOURS."""
import json, sys
from datetime import datetime, timezone
folder, most, hours = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
st = json.load(open(f"{folder}/status.json")); only = st.get("only") or ""
# After an hourly run, status.json also lists maps carried over from earlier runs; count only the ones tried this time.
bad = [m for k, m in st["maps"].items() if not m["ok"] and k.startswith(only)]


def old(m):
    if not m.get("kept_previous") or not m.get("updated"):
        return True
    return (datetime.now(timezone.utc) - datetime.fromisoformat(m["updated"])).total_seconds() > hours * 3600


names = lambda ms: ", ".join(m["title"] for m in ms)
stale = [m for m in bad if old(m)]
if len(bad) > most:
    print(f"::error::{len(bad)} maps could not be drawn: {names(bad)}. See the warnings above for why.")
if stale:
    print(f"::error::No copy from the past {hours:g} hours for: {names(stale)}. See the warnings above for why.")
if len(bad) > most or stale:
    sys.exit(1)
print(f"::warning::{len(bad)} map(s) could not be drawn: {names(bad)}. The run passes because the previous copies are under {hours:g} hours old.")
