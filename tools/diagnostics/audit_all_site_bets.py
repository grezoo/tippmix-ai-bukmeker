import sys
sys.path.insert(0, ".")
from database.db import db
from auditor.settlement import settlement_engine

print("=" * 80)
print("  TELJES HONLAP ÉS ADATBÁZIS MECCS & EREDMÉNY AUDIT")
print("=" * 80)

# 1. Lekérjük az összes rögzített fogadást (utolsó 15 db)
with db.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("""
        SELECT id, event_code, match_desc, sport, league, bet_market, selection,
               odds_taken, stake_huf, potential_payout_huf, status, profit_loss_huf,
               final_score, placed_at, settled_at
        FROM virtual_bets
        ORDER BY id DESC
        LIMIT 15
    """)
    rows = [dict(r) for r in cur.fetchall()]

print(f"Vizsgált tétek száma a felületről: {len(rows)} db\n")
for r in rows:
    sc = r.get("final_score") or "N/A"
    pnl = f"{r.get('profit_loss_huf'):+,.0f} Ft" if r.get('profit_loss_huf') is not None else "-"
    print(f"  ID #{r['id']} | Kód: {r.get('event_code','?')} | {r.get('match_desc')}")
    print(f"    Tipp: {r.get('selection')} | Odds: {r.get('odds_taken')} | Tét: {r.get('stake_huf'):,.0f} Ft | Státusz: {r.get('status')} | Eredmény: {sc} | PnL: {pnl}")
    print(f"    Időpont: {r.get('placed_at')}")
    print("-" * 80)
