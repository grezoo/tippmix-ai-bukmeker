import sys
sys.path.insert(0, ".")
from data_collectors.szerencsejatek_api import SzerencsejatekCollector
sc = SzerencsejatekCollector()
szrt = sc.fetch_live_and_upcoming_matches(max_pages=5)
leagues = sorted(set(m.get("league","?") for m in szrt))
print(f"Aktiv ligak ma ({len(leagues)} db):")
for l in leagues:
    cnt = sum(1 for m in szrt if m.get("league")==l)
    sp = next((m.get("sport","?") for m in szrt if m.get("league")==l), "?")
    print(f"  [{sp}] {l} ({cnt} meccsel)")
