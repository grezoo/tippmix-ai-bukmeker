import sys, requests
sys.path.insert(0, ".")
import config

key = config.ODDS_API_KEY
r = requests.get(f"https://api.the-odds-api.com/v4/sports/?apiKey={key}&all=false", timeout=10)
print("Status:", r.status_code)
print("Kvota maradt:", r.headers.get("x-requests-remaining", "?"))
if r.status_code == 200:
    data = r.json()
    print(f"Aktiv sportok szama: {len(data)}\n")
    by_group = {}
    for s in data:
        g = s.get("group","?")
        by_group.setdefault(g, []).append(s.get("key"))
    for g, keys in sorted(by_group.items()):
        print(f"  {g} ({len(keys)} db): {', '.join(keys[:5])}{'...' if len(keys)>5 else ''}")
