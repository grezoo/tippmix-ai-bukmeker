import sys, time, requests
sys.stdout.reconfigure(encoding='utf-8')

session = requests.Session()
url = 'https://tippmix-ai-bukmeker.onrender.com'
session.post(f"{url}/api/login", json={"password": "szelveny2026"})

for attempt in range(1, 8):
    r_health = session.get(f"{url}/healthz")
    r_man = session.get(f"{url}/manifest.json")
    r_sw = session.get(f"{url}/sw.js")
    r_play = session.get(f"{url}/player")
    
    ok_h = r_health.status_code == 200 and 'ALIVE' in r_health.text
    ok_m = r_man.status_code == 200 and 'Alíz App' in r_man.text
    ok_s = r_sw.status_code == 200 and 'aliz-bet-cache' in r_sw.text
    ok_hud = 'LOTTÓZÓI KASSZÁS HUD' in r_play.text
    
    print(f"Próbálkozás {attempt}: Healthz: {ok_h} | Manifest: {ok_m} | SW: {ok_s} | Cashier HUD: {ok_hud}")
    if ok_h and ok_m and ok_s and ok_hud:
        print("🏆 SIKER: Minden optimalizáció és a PWA infrastruktúra élesben igazolva a Renderen!")
        break
    time.sleep(10)
