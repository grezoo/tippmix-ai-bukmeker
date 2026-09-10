import sys, time, requests
sys.stdout.reconfigure(encoding='utf-8')

session = requests.Session()
url = 'https://tippmix-ai-bukmeker.onrender.com'
session.post(f"{url}/api/login", json={"password": "szelveny2026"})

for attempt in range(1, 7):
    r = session.get(f"{url}/portfolio")
    ok1 = 'Megnyitás: Tippmix Szelvények' in r.text
    ok2 = 'href="/lottoeu"' in r.text
    ok3 = 'href="/lotto"' in r.text
    print(f"Próbálkozás {attempt}: Tippmix link: {ok1} | Euro link: {ok2} | Ötöslottó link: {ok3}")
    if ok1 and ok2 and ok3:
        print("🏆 SIKER: Mindhárom nagy mátrix widget kattintható és élesben fut a Renderen!")
        break
    time.sleep(10)
