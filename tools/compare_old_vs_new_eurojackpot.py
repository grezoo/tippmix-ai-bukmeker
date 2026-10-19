import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.eurojackpot_engine import eurojackpot_engine

draws = eurojackpot_engine.load_draws()
print(f"Összes modern húzás a vizsgálathoz: {len(draws)} db")

# A régi merev 10 szelvény a dashboardból
old_pro_tickets = [
    { "id": 1, "main": [7, 9, 26, 37, 42], "euro": [7, 8] },
    { "id": 2, "main": [7, 11, 16, 27, 42], "euro": [6, 12] },
    { "id": 3, "main": [7, 11, 16, 32, 45], "euro": [3, 5] },
    { "id": 4, "main": [7, 11, 26, 27, 32], "euro": [1, 5] },
    { "id": 5, "main": [7, 16, 26, 42, 45], "euro": [3, 9] },
    { "id": 6, "main": [7, 16, 32, 37, 42], "euro": [2, 11] },
    { "id": 7, "main": [9, 11, 26, 32, 37], "euro": [3, 7] },
    { "id": 8, "main": [9, 11, 32, 42, 45], "euro": [5, 10] },
    { "id": 9, "main": [9, 16, 27, 32, 37], "euro": [7, 12] },
    { "id": 10, "main": [9, 16, 27, 42, 45], "euro": [2, 3] }
]

test_draws = draws[:50] # Elmúlt 50 sorsolás (kb. fél év)

old_paying_draws = 0
old_total_tier3_plus = 0
old_total_tier4_plus = 0
old_near_miss_count = 0 # hányszor volt pont 1 távolságra

new_paying_draws = 0
new_total_tier3_plus = 0
new_total_tier4_plus = 0

for d in test_draws:
    m_win = d["main_numbers"]
    e_win = d["euro_numbers"]
    
    # Régi kiértékelése
    res_old = eurojackpot_engine.backtest_draw(old_pro_tickets, m_win, e_win)
    if res_old["has_payout"]:
        old_paying_draws += 1
    for det in res_old["details"]:
        if det["main_hits"] >= 3: old_total_tier3_plus += 1
        if det["main_hits"] >= 4: old_total_tier4_plus += 1

    # Új dinamikus szelvények kiértékelése
    new_pkg = eurojackpot_engine.generate_tickets("pro", custom_seed=int(d["draw_id"]) if d["draw_id"].isdigit() else 42)
    res_new = eurojackpot_engine.backtest_draw(new_pkg["tickets"], m_win, e_win)
    if res_new["has_payout"]:
        new_paying_draws += 1
    for det in res_new["details"]:
        if det["main_hits"] >= 3: new_total_tier3_plus += 1
        if det["main_hits"] >= 4: new_total_tier4_plus += 1

print("\n" + "="*70)
print(f"📊 ÖSSZEHASONLÍTÓ BACKTEST ({len(test_draws)} ELMÚLT VALÓS SORSOLÁSON)")
print("="*70)
print(f"{'Metrika':<35} | {'RÉGI Merev 10 Szám':<16} | {'ÚJ Dinamikus Motor'}")
print("-" * 70)
print(f"{'Fizető húzások aránya':<35} | {old_paying_draws}/{len(test_draws)} ({old_paying_draws/len(test_draws)*100:.1f}%)     | {new_paying_draws}/{len(test_draws)} ({new_paying_draws/len(test_draws)*100:.1f}%)")
print(f"{'Legalább 3 főszám találat':<35} | {old_total_tier3_plus:<16} | {new_total_tier3_plus}")
print(f"{'Legalább 4 főszám találat':<35} | {old_total_tier4_plus:<16} | {new_total_tier4_plus}")
print("="*70)
