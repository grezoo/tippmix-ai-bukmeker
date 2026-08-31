import requests
import json
from datetime import datetime, timedelta

now = datetime.now()
start_str = now.strftime("%Y-%m-%dT00:00:00+02:00")
end_str = (now + timedelta(days=7)).strftime("%Y-%m-%dT23:59:59+02:00")

url = "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Content-Type": "application/json;charset=UTF-8"
}

payload = {
    "search": "",
    "sportId": None,
    "competitionGroupId": None,
    "competitionOrAliasId": None,
    "eventTypes": ["prematch"],
    "marketTypes": [],
    "minDate": start_str,
    "maxDate": end_str,
    "pageSize": 10,
    "page": 1,
    "minOdds": None,
    "maxOdds": None
}

try:
    resp = requests.post(url, headers=headers, json=payload, timeout=10)
    print("STATUS CODE:", resp.status_code)
    print("CONTENT TYPE:", resp.headers.get("Content-Type"))
    data = resp.json()
    print("KEYS:", list(data.keys()) if isinstance(data, dict) else len(data))
    events = data.get("events") or data.get("data") or []
    print("EVENTS COUNT:", len(events))
    if events:
        print("SAMPLE FIRST EVENT:")
        print(json.dumps(events[0], indent=2, ensure_ascii=False)[:600])
except Exception as e:
    print("ERROR:", e)
