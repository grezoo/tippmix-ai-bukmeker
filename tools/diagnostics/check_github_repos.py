import requests

r = requests.get("https://api.github.com/users/grezoo/repos?per_page=100", timeout=10)
if r.status_code == 200:
    repos = r.json()
    print(f"Grezoo repositorik száma: {len(repos)}")
    for repo in repos:
        name = repo.get("name")
        url = repo.get("html_url")
        desc = repo.get("description") or ""
        updated = repo.get("updated_at")
        print(f"  {name:<30} | {updated} | {desc}")
else:
    print("Status:", r.status_code)
