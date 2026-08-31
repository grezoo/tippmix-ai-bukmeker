import requests

endpoints = [
    "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1",
    "https://api.tippmix.hu/tippmix/events?compatibility=v1",
    "https://api.tippmix.hu/api/events",
    "https://api.tippmix.hu/v1/tippmix/events",
    "https://api.tippmix.hu/v2/events",
    "https://api.tippmix.hu/events",
    "https://api.tippmixpro.hu/v2/tippmix/events?compatibility=v1",
    "https://api.tippmixpro.hu/v1/events",
    "https://www.tippmix.hu/api/events"
]

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.tippmix.hu",
    "Referer": "https://www.tippmix.hu/"
}

for ep in endpoints:
    try:
        r = requests.get(ep, headers=headers, timeout=5)
        ctype = r.headers.get('Content-Type', '')
        print(f"{ep} -> {r.status_code} | {ctype}")
        if r.status_code == 200:
            print(f"  FOUND LIVE DATA! Preview: {r.text[:250]}")
    except Exception as e:
        print(f"{ep} -> ERROR: {e}")
