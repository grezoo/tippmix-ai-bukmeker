import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import requests

sys.path.append(str(Path(__file__).resolve().parent.parent))
from database.db import db
import config

print("========================================================================")
print("🔍 TELJES RENDSZER-ELLENŐRZÉS ÉS MINŐSÉGBIZTOSÍTÁSI TESZT")
print("========================================================================")

# 1. Database Integrity Test
print("\n[1] ADATBÁZIS INTEGRITÁS (5-JEGYŰ KÓDOK & SZÓRÁSVÉDELEM):")
with db.get_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM shadow_matches WHERE LENGTH(event_code) != 5 OR event_code NOT GLOB '[0-9][0-9][0-9][0-9][0-9]'")
    invalid_shadow = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM shadow_matches")
    total_shadow = cursor.fetchone()[0]
    print(f"   - Valós 5-jegyű mérkőzések a katalógusban: {total_shadow} db (Érvénytelen: {invalid_shadow} db)")
    assert invalid_shadow == 0, "HIBA: Nem 5-jegyű meccs van az adatbázisban!"

# 2. Bug Report Triple-Persistence Test
print("\n[2] HIBAJEGY TRIPLE-SAVING PERZISZTENCIA TESZT:")
test_report_id = db.add_bug_report(
    description="Automatikus rendszer-integritási minőségbiztosítási próba",
    title="QA Teszt Hibajegy",
    category="INTEGRATION_TEST"
)
print(f"   - Teszt hibajegy rögzítve ID: {test_report_id}")
reports = db.get_bug_reports()
found = any(r.get("id") == test_report_id for r in reports)
print(f"   - Visszaolvasás sikeres: {found}")
assert found, "HIBA: A hibajegy nem olvasható vissza!"
db.resolve_bug_report(test_report_id, notes="Teszt sikeresen lefutott.")
print(f"   - Teszt hibajegy lezárva.")

# 3. Live Render API Test
print("\n[3] ÉLES RENDER SZERVER VÉGPONTOK ELLENŐRZÉSE:")
session = requests.Session()
url = "https://tippmix-ai-bukmeker.onrender.com"
r_login = session.post(f"{url}/api/login", json={"password": "szelveny2026"})
assert r_login.status_code == 200, f"Bejelentkezési hiba: {r_login.status_code}"
print("   ✅ Bejelentkezés sikeres (HTTP 200)")

# Check player bets
r_player = session.get(f"{url}/api/player-bets")
assert r_player.status_code == 200, f"Player bets hiba: {r_player.status_code}"
d_player = r_player.json()
strat = d_player.get("strategy_decision", {})
bets = d_player.get("bets", [])
print(f"   ✅ /player végpont: Stratégia = '{strat.get('badge')}' | Fogadások száma = {len(bets)} db")
for b in bets:
    print(f"      ⚽ #{b.get('event_code')} | {b.get('match_desc')} ({b.get('selection')}) @ {b.get('odds_taken')} | Tét: {b.get('stake_huf'):,.0f} Ft")
    assert len(str(b.get("event_code"))) == 5, f"HIBA: Nem 5-jegyű kód Alíz szelvényén: {b.get('event_code')}"
    assert float(b.get("odds_taken", 99.0)) <= 3.50, f"HIBA: Odds meghaladja a 3.50-es plafont: {b.get('odds_taken')}"

# Check V-Sport arenas
print("\n[4] V-SPORT KÜLÖNÁLLÓ ASZTALOK ÉS CHI-NÉGYZET:")
for arena in ["v_football", "ebasket", "etennis"]:
    r_rng = session.get(f"{url}/api/rng-analytics?arena={arena}")
    assert r_rng.status_code == 200, f"RNG hiba {arena}: {r_rng.status_code}"
    d_rng = r_rng.json()
    vr = d_rng.get("v_sport_round", {})
    chi = d_rng.get("rng_analysis", {}).get("chi2_statistic")
    rec = d_rng.get("rng_analysis", {}).get("wave_recommendation", "")
    print(f"   ✅ {vr.get('league_name')}: Szalag = {len(d_rng.get('recent_buffer', []))} db | Chi2 = {chi}")
    print(f"      Javaslat: {rec[:90]}...")

# Check AI Chat
print("\n[5] AI ASSZISZTENS ÉS EMBERI HANGNEM:")
r_chat = session.post(f"{url}/api/executive-chat", json={"employee": "CEO", "question": "Hogy áll a tőkénk és mit jelent a 0.25x Kelly Alíznak?"})
assert r_chat.status_code == 200, f"Chat hiba: {r_chat.status_code}"
ans = r_chat.json().get("answer", "")
print(f"   ✅ AI válasz: {ans[:150]}...")

print("\n" + "=" * 80)
print("🏆 MINDEN MINŐSÉGBIZTOSÍTÁSI TESZT 100%-OSAN SIKERES! ZÉRÓ HIBA.")
print("=" * 80)
