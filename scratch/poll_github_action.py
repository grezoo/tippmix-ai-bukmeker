import sys
import time
import requests
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import GITHUB_TOKEN

url = "https://api.github.com/repos/grezoo/tippmix-ai-bukmeker/actions/runs"
headers = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json"
}

print("Várakozás a GitHub Actions felhős futására...")
for attempt in range(1, 10):
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            runs = r.json().get("workflow_runs", [])
            if runs:
                latest = runs[0]
                name = latest.get("name")
                status = latest.get("status")
                conclusion = latest.get("conclusion")
                created_at = latest.get("created_at")
                updated_at = latest.get("updated_at")
                print(f"[{attempt}] Név: {name} | Státusz: {status} | Eredmény: {conclusion} (Indult: {created_at})")
                if status == "completed":
                    print(f"\n🏆 GITHUB ACTIONS SIKERESEN BEFEJEZŐDÖTT ({conclusion})!")
                    break
        else:
            print(f"[{attempt}] GitHub API status: {r.status_code}")
    except Exception as e:
        print("Hiba:", e)
    time.sleep(10)
