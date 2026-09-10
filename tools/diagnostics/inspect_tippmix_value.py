import requests, re

url = "https://tippmix-value.onrender.com"
r = requests.get(url, timeout=10)
html = r.text

clean_text = re.sub(r'<style[\s\S]*?</style>', '', html)
clean_text = re.sub(r'<script[\s\S]*?</script>', '', clean_text)
clean_text = re.sub(r'<[^>]+>', '\n', clean_text)
lines = [l.strip() for l in clean_text.split('\n') if l.strip()]

for l in lines[:40]:
    safe_l = l.encode("ascii", "replace").decode("ascii")
    print(" ", safe_l)
