import requests
url = "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1"
headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Content-Type": "application/json;charset=UTF-8"}
payload = {"search": "NB I", "sportId": 1, "pageSize": 10, "page": 1}
r = requests.post(url, headers=headers, json=payload, timeout=10)
events = r.json().get("events", [])
for ev in events:
    print("Mérkőzés:", ev.get("eventName"), ev.get("eventDate"))
    for mkt in ev.get("markets", []):
        mname = mkt.get("marketName", "")
        mcode = mkt.get("marketRealNo", "")
        outs = mkt.get("outcomes", [])
        out_str = ", ".join([f"{o.get('outcomeName')}: {o.get('fixedOdds')}" for o in outs])
        print(f"  [{mcode}] {mname}: {out_str}")
