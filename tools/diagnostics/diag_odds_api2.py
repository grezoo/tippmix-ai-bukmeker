import sys, requests
sys.path.insert(0, ".")
import config

key = config.ODDS_API_KEY
# Teszteljem az EPL endpointot direktbe
url = f"https://api.the-odds-api.com/v4/sports/soccer_epl/odds/?apiKey={key}&regions=eu&markets=h2h&bookmakers=pinnacle"
r = requests.get(url, timeout=10)
print("Status:", r.status_code)
print("Headers quota remained:", r.headers.get("x-requests-remaining", "N/A"))
print("Headers quota used:", r.headers.get("x-requests-used", "N/A"))
if r.status_code == 200:
    data = r.json()
    print("Merkozesek szama (EPL):", len(data))
    if data:
        print("Elso:", data[0].get("home_team"), "vs", data[0].get("away_team"))
elif r.status_code == 401:
    print("401 UNAUTHORIZED - az API kulcs ervenytelen!")
elif r.status_code == 422:
    print("422 - A sport nem letezik vagy nem aktiv jelenleg")
    print(r.text[:300])
else:
    print("Hiba valasz:", r.text[:300])
    
print()

# Ellenorizzuk az osszes sport listajat
url2 = f"https://api.the-odds-api.com/v4/sports/?apiKey={key}&all=false"
r2 = requests.get(url2, timeout=10)
print("Elerheto aktiv sportok (inseason):", r2.status_code)
if r2.status_code == 200:
    sports_data = r2.json()
    soccer = [s for s in sports_data if "soccer" in s.get("key","")]
    print("Futball ligak jelenleg aktivan:")
    for s in soccer[:10]:
        print(f"  {s.get('key')} - {s.get('title')} (active: {s.get('active')})")
