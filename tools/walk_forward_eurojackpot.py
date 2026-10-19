import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.eurojackpot_engine import eurojackpot_engine

draws = eurojackpot_engine.load_draws()
print(f"Összes modern húzás: {len(draws)} db")

# Walk-forward teszt: az 50 legutóbbi húzásra úgy generálunk, hogy mindig CSAK a megelőző húzásokat látja a motor!
eval_draws = draws[:60]

hits_old = 0
hits_new = 0
paying_old = 0
paying_new = 0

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

for i in range(len(eval_draws)):
    target_draw = eval_draws[i]
    # Csak az ezt megelőző történeti adatok
    history_prior = draws[i+1:]
    if len(history_prior) < 50:
        continue

    stats = eurojackpot_engine.analyze_frequencies_and_bands(history_prior)
    pool = eurojackpot_engine._generate_candidate_pool(stats)
    
    # Új szelvények
    tickets_new = []
    template = [
        [0, 1, 4, 7, 8], [0, 2, 3, 5, 8], [0, 2, 3, 6, 9], [0, 2, 4, 5, 6],
        [0, 3, 4, 8, 9], [0, 3, 6, 7, 8], [1, 2, 4, 6, 7], [1, 2, 6, 8, 9],
        [1, 3, 5, 6, 7], [1, 3, 5, 8, 9]
    ]
    for idx, indices in enumerate(template):
        combo = sorted([pool[j % len(pool)] for j in indices])
        tickets_new.append({
            "id": idx + 1,
            "main": combo,
            "euro": eurojackpot_engine.proven_euro_pairs[idx]
        })

    r_old = eurojackpot_engine.backtest_draw(old_pro_tickets, target_draw["main_numbers"], target_draw["euro_numbers"])
    r_new = eurojackpot_engine.backtest_draw(tickets_new, target_draw["main_numbers"], target_draw["euro_numbers"])

    if r_old["has_payout"]: paying_old += 1
    if r_new["has_payout"]: paying_new += 1

print("\n" + "="*70)
print(f"🎯 WALK-FORWARD REAL-TIME SZIMULÁCIÓ ({len(eval_draws)} EGYMÁST KÖVETŐ HÚZÁS)")
print("="*70)
print(f"Régi fix szelvény fizető húzások: {paying_old} / {len(eval_draws)} ({paying_old/len(eval_draws)*100:.1f}%)")
print(f"Új dinamikus szelvény fizető húzások: {paying_new} / {len(eval_draws)} ({paying_new/len(eval_draws)*100:.1f}%)")
print("="*70)
