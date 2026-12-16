"""Collect official reports and forecasts as plain text for the two weekly maps."""
import html, json, re, time, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "BWO Weather Summary (github.com/johnbwoweather-lgtm/Weather-Summary)"}
WPC = "https://www.wpc.ncep.noaa.gov/discussions/hpcdiscussions.php?disc="


def get(url, tries=3):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read().decode("utf8", "replace")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(10)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def storm_reports(now):
    """NWS local storm reports for the past 7 days (Iowa Environmental Mesonet)."""
    groups, seen = defaultdict(list), set()
    for d in range(7):
        a, b = now - timedelta(days=d + 1), now - timedelta(days=d)
        u = f"https://mesonet.agron.iastate.edu/geojson/lsr.geojson?sts={a:%Y-%m-%dT%H:%MZ}&ets={b:%Y-%m-%dT%H:%MZ}"
        for f in json.loads(get(u))["features"]:
            p, (lon, lat) = f["properties"], f["geometry"]["coordinates"][:2]
            if not (-125 <= lon <= -66 and 24 <= lat <= 50):
                continue
            kind = (p.get("typetext") or "").upper()
            key = (kind, p.get("valid"), p.get("city"), p.get("magnitude"))
            if key in seen:
                continue
            seen.add(key)
            groups[kind].append((num(p.get("magnitude")) or 0, p, lon, lat))
    if not groups:
        raise RuntimeError("No storm reports were returned")
    out = ["Report counts: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(groups.items(), key=lambda x: -len(x[1])))]

    def line(mag, p, lon, lat, n=110):
        m = f" {mag:g} {p.get('unit') or ''}".rstrip() if mag else ""
        note = " ".join((p.get("remark") or "").split())[:n]
        return f"- {str(p.get('valid'))[:16]}Z {p.get('city')}, {p.get('county')} Co., {p.get('state')} ({lat:.2f},{lon:.2f}){m}. {note}"

    plan = [("SNOW", 2, 45), ("HEAVY SNOW", 2, 20), ("BLIZZARD", 1, 10), ("ICE STORM", 2, 15), ("FREEZING RAIN", 1, 10),
            ("TORNADO", 9, 40), ("HAIL", 1, 15), ("TSTM WND GST", 1, 20), ("NON-TSTM WND GST", 2, 35), ("HIGH SUST WINDS", 1, 10),
            ("RAIN", 2, 25), ("HEAVY RAIN", 2, 35), ("FLASH FLOOD", 2, 30), ("FLOOD", 2, 25), ("COASTAL FLOOD", 1, 8), ("WILDFIRE", 2, 10),
            ("TSTM WND DMG", 1, 12), ("EXTREME COLD", 1, 8), ("EXTREME HEAT", 1, 8), ("DENSE FOG", 1, 5), ("TROPICAL CYCLONE", 2, 10)]
    for kind, per_state, total in plan:
        rows, used, keep = sorted(groups.get(kind, []), key=lambda r: -r[0]), Counter(), []
        for r in rows:
            if used[r[1].get("state")] < per_state and len(keep) < total:
                used[r[1].get("state")] += 1
                keep.append(line(*r))
        if keep:
            out.append(f"\n{kind} (largest by state, {len(rows)} reports in all):\n" + "\n".join(keep))
    return "\n".join(out)


def wpc(code, now):
    """A live Weather Prediction Center discussion; stops if it is out of date."""
    page = get(WPC + code + f"&t={int(now.timestamp())}")
    m = re.search(r"<pre[^>]*>(.*?)</pre>", page, re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", m.group(1) if m else page)).strip()
    stamp = re.search(r"\d{3,4} [AP]M E[SD]T \w{3} (\w{3} \d{1,2} \d{4})", text)
    if not stamp:
        raise RuntimeError(f"No issue time found in WPC {code}: {text[:200]}")
    age = now.date() - datetime.strptime(stamp.group(1), "%b %d %Y").date()
    if not timedelta(0) <= age + timedelta(days=1) <= timedelta(days=3):
        raise RuntimeError(f"WPC {code} is out of date: {stamp.group(0)}")
    return text[:16000]


def alerts():
    """Warnings and watches now in effect, counted by type and state."""
    c = defaultdict(Counter)
    for f in json.loads(get("https://api.weather.gov/alerts/active?status=actual&message_type=alert,update"))["features"]:
        p = f["properties"]
        if re.search("Warning|Watch", p["event"]) and not re.search("Marine|Gale|Seas|Storm Warning$|Freezing Spray|Surf|Rip", p["event"]):
            for s in {g[:2] for g in (p.get("geocode") or {}).get("UGC", [])}:
                c[p["event"]][s] += 1
    return "\n".join(f"- {k}: " + ", ".join(f"{s} {n}" for s, n in v.most_common(14)) for k, v in c.items()) or "none"


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    for name, f in (("REPORTS", lambda: storm_reports(now)), ("SHORT", lambda: wpc("pmdspd", now)),
                    ("EXTENDED", lambda: wpc("pmdepd", now)), ("ALERTS", alerts)):
        t = f()
        print(f"=== {name}: {len(t)} characters\n{t[:5000]}\n")
