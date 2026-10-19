import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.eurojackpot_engine import eurojackpot_engine

print("=== 1. EUROJACKPOT SORSOLÁSOK BETÖLTÉSE ===")
draws = eurojackpot_engine.load_draws()
print(f"Betöltött modern sorsolások száma: {len(draws)}")
if draws:
    latest = draws[0]
    print(f"Legfrissebb elérhető húzás: {latest['date']} | Fő: {latest['main_numbers']} | Euro: {latest['euro_numbers']}")

print("\n=== 2. PRO MESTER CSOMAG DINAMIKUS GENERÁLÁSA ===")
pro_pkg = eurojackpot_engine.generate_tickets("pro")
print(f"Csomag: {pro_pkg['title']}")
print(f"Bázishalmaz mérete: {pro_pkg['pool_size']} db szám: {pro_pkg['candidate_pool']}")
print(f"Generált szelvények száma: {len(pro_pkg['tickets'])}")

for t in pro_pkg['tickets'][:5]:
    print(f"   Szelvény #{t['id']}: Fő: {t['main']} (összeg: {t['sum']}, páros: {t['evens']}, páratlan: {t['odds']}) | Euro: {t['euro']}")

print("\n=== 3. TESZT KIÉRTÉKELÉS EGY VALÓS HÚZÁSSAL SZEMBEN ===")
if draws:
    eval_res = eurojackpot_engine.backtest_draw(pro_pkg['tickets'], latest['main_numbers'], latest['euro_numbers'])
    print(f"Fizető szelvények száma: {eval_res['paying_tickets']} / {eval_res['total_tickets']}")
    for d in eval_res['details']:
        if d['is_paying']:
            print(f"   🎉 NYERŐ SZELVÉNY #{d['ticket_id']}: {d['main_hits']} fő + {d['euro_hits']} euro találat -> Osztály: {d['tier']}")
        else:
            print(f"   Szelvény #{d['ticket_id']}: {d['main_hits']} fő + {d['euro_hits']} euro")
