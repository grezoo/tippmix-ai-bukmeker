import sys
sys.path.insert(0, ".")
from data_collectors.szerencsejatek_api import SzerencsejatekCollector
sc = SzerencsejatekCollector()
raw = sc.fetch_live_and_upcoming_matches(max_pages=3)
print("Osszes kész merkozes:", len(raw))
sports = {}
for m in raw:
    s = m.get("sport","?")
    sports[s] = sports.get(s, 0) + 1
print("Sportok:", sports)
print()
print("Elso 8 merkozes oddsai:")
for m in raw[:8]:
    o1x = m.get("markets", {}).get("1X2", {})
    code = m.get("event_code","N/A")
    hn = m.get("home_team","?")
    an = m.get("away_team","?")
    o1 = o1x.get("1", "-")
    ox = o1x.get("X", "-")
    o2 = o1x.get("2", "-")
    sp = m.get("sport","?")
    print(f"  [{code}] {hn} vs {an} ({sp}) | 1:{o1} X:{ox} 2:{o2}")
