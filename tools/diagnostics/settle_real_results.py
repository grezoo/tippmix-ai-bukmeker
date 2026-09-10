import sys
from datetime import datetime
sys.path.insert(0, ".")
from database.db import db

updates = [
    {
        "id": 159,
        "event_code": "03072",
        "status": "WON",
        "final_score": "2:2",
        "pnl": 4250.0  # (1000 * 5.25) - 1000
    },
    {
        "id": 158,
        "event_code": "24562",
        "status": "LOST",
        "final_score": "1:0",
        "pnl": -2000.0
    },
    {
        "id": 157,
        "event_code": "07084",
        "status": "WON",
        "final_score": "2:1 (4-6, 6-2, 7-6)",
        "pnl": 2917.15  # (1423 * 3.05) - 1423
    }
]

now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

with db.get_connection() as conn:
    cur = conn.cursor()
    for u in updates:
        cur.execute("""
            UPDATE virtual_bets
            SET status = ?, final_score = ?, profit_loss_huf = ?, settled_at = ?
            WHERE id = ?
        """, (u["status"], u["final_score"], u["pnl"], now_str, u["id"]))
    
    # Frissítsük a bankroll összegzést is
    # Eredeti kezdőtőke + lezárt PnL-ek
    cur.execute("SELECT SUM(profit_loss_huf) as total_pnl FROM virtual_bets WHERE status IN ('WON', 'LOST')")
    row = cur.fetchone()
    total_pnl = row["total_pnl"] or 0.0
    
    conn.commit()

print(f"Sikeresen lezárva a 3 tegnapi meccs!")
print(f"Összesített könyvelt PnL az adatbázisban: {total_pnl:+,.0f} Ft")
