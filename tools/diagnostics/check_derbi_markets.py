import requests
url = "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1"
headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Content-Type": "application/json;charset=UTF-8"}
payload = {"search": "FTC -", "sportId": 1, "pageSize": 1, "page": 1}
r = requests.post(url, headers=headers, json=payload, timeout=10)
events = r.json().get("events", [])
if events:
    ev = events[0]
    print("Mérkőzés:", ev.get("eventName"))
    for mkt in ev.get("markets", []):
        mname = mkt.get("marketName", "")
        mcode = mkt.get("marketRealNo", "")
        outs = mkt.get("outcomes", [])
        out_str = ", ".join([f"{o.get('outcomeName')}: {o.get('fixedOdds')}" for o in outs])
        print(f"  [{mcode}] {mname}: {out_str}")
