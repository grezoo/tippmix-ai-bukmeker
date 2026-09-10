import sys
sys.path.insert(0, ".")
from data_collectors.szerencsejatek_api import SzerencsejatekCollector

sc = SzerencsejatekCollector()
raw = sc.fetch_live_and_upcoming_matches(max_pages=8)
hungarian = []
for m in raw:
    l = str(m.get("league","")).lower()
    h = str(m.get("home_team","")).lower()
    a = str(m.get("away_team","")).lower()
    if any(k in l or k in h or k in a for k in ["magyar", "otp", "nb i", "nb ii", "ferencv", "ujpest", "feherv", "paks", "debrecen", "diosgy", "zalaeg"]):
        hungarian.append(m)

print(f"Talalt magyar esemenyek: {len(hungarian)} db")
for m in hungarian:
    code = m.get("event_code", m.get("id", "?"))
    league = m.get("league", "?")
    desc = f"{m.get('home_team')} vs {m.get('away_team')}"
    o1x = m.get("markets", {}).get("1X2", {})
    print(f"  [{code}] {league} | {desc}")
    print(f"       1: {o1x.get('1', '-')} | X: {o1x.get('X', '-')} | 2: {o1x.get('2', '-')}")
