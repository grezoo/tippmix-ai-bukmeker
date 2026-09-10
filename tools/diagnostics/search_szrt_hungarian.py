import requests, json
from datetime import datetime, timedelta

url = "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Content-Type": "application/json;charset=UTF-8",
    "Origin": "https://www.tippmix.hu",
    "Referer": "https://www.tippmix.hu/"
}

now = datetime.now()
payload = {
    "search": "NB I",
    "sportId": 1,
    "competitionGroupId": None,
    "competitionOrAliasId": None,
    "eventTypes": ["prematch"],
    "marketTypes": [],
    "minDate": now.strftime("%Y-%m-%dT00:00:00+02:00"),
    "maxDate": (now + timedelta(days=14)).strftime("%Y-%m-%dT23:59:59+02:00"),
    "pageSize": 50,
    "page": 1
}

r = requests.post(url, headers=headers, json=payload, timeout=10)
print("Status:", r.status_code)
if r.status_code == 200:
    data = r.json()
    events = data.get("events", [])
    print(f"Talalt 'NB I' esemenyek szama: {len(events)}")
    for ev in events:
        c = ev.get("eventRealNo", ev.get("eventId"))
        h = ev.get("eventHomeTeamName")
        a = ev.get("eventAwayTeamName")
        st = ev.get("eventStartDate")
        print(f"  [{c}] {h} vs {a} | Idopont: {st}")

# Probaljuk a 'Ferencváros' keresessel is
payload["search"] = "Ferencv"
r2 = requests.post(url, headers=headers, json=payload, timeout=10)
if r2.status_code == 200:
    data2 = r2.json()
    events2 = data2.get("events", [])
    print(f"\nTalalt 'Ferencváros' esemenyek szama: {len(events2)}")
    for ev in events2:
        c = ev.get("eventRealNo", ev.get("eventId"))
        h = ev.get("eventHomeTeamName")
        a = ev.get("eventAwayTeamName")
        st = ev.get("eventStartDate")
        print(f"  [{c}] {h} vs {a} | Idopont: {st}")
