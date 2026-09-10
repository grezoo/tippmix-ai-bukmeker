import requests
from pathlib import Path
r = requests.get("https://tippmix-value.onrender.com", timeout=10)
Path("tippmix_value_source.html").write_text(r.text, encoding="utf-8")
print("Saved, length:", len(r.text))
