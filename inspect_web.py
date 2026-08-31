import requests
import re

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "hu-HU,hu;q=0.9,en-US;q=0.8,en;q=0.7"
}

try:
    resp = requests.get("https://www.tippmix.hu/", headers=headers, timeout=10)
    print("www.tippmix.hu status:", resp.status_code)
    # search for api endpoints in html
    matches = re.findall(r'(https?://[^"\'\s<>]+|/[a-zA-Z0-9_\-\./]+api[a-zA-Z0-9_\-\./\?]*)', resp.text)
    print("Found potential API matches in HTML:")
    for m in set(matches):
        if "api" in m.lower() or "event" in m.lower() or "json" in m.lower():
            print(" -", m)
except Exception as e:
    print("Error fetching tippmix.hu:", e)
