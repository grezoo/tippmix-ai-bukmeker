import sys, json
from datetime import datetime
from pathlib import Path
sys.path.insert(0, ".")
from database.db import db

# 1. Mentes kulon JSON audit fajlba
audit_data = {
    "date": "2026-09-06",
    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "purpose": "OTP Bank Liga Élő Teszt & Szembesítés a Valósággal",
    "bets": [
        {
            "event_code": "24562",
            "match_desc": "ZTE - Puskás Akadémia",
            "kickoff": "2026-09-06 15:30",
            "selection": "X",
            "odds_taken": 3.30,
            "bet_type": "Fő Értékfogadás (Fegyelmezett)",
            "hypothetical_stake_huf": 2000,
            "potential_payout_huf": 6600,
            "hypothesis": "A Puskás idegenben sebezhető, a ZTE hazai katlanja kiegyenlíti az esélyeket. 3.30-as szorzó kiváló érték."
        },
        {
            "event_code": "03072",
            "match_desc": "FTC - Újpest (Derbi)",
            "kickoff": "2026-09-06 17:45",
            "selection": "X",
            "odds_taken": 5.25,
            "bet_type": "Bónusz Elárazás-vadászat (Tömeg-torzítás ellen)",
            "hypothetical_stake_huf": 1000,
            "potential_payout_huf": 5250,
            "hypothesis": "A Fradi 1.40-es oddsát a tömeg nyomta le. Az 5.25-ös döntetlen szorzó példátlanul fel van árazva egy örökrangadón."
        }
    ]
}

out_path = Path("exports") / "special_nb1_audit_2026-09-06.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(audit_data, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Audit fájl elmentve: {out_path}")

# 2. Mentes az adatbazisba is kovetes celjabol
with db.get_connection() as conn:
    cur = conn.cursor()
    for b in audit_data["bets"]:
        cur.execute("""
            INSERT INTO virtual_bets (
                match_id, match_desc, sport, league, bet_market,
                selection, odds_taken, model_probability, market_vig_free_prob,
                ev_percentage, stake_huf, potential_payout_huf, status,
                rationale, math_reasoning, risk_mode, event_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            f"SZ_NB1_{b['event_code']}",
            b["match_desc"],
            "football",
            "OTP Bank Liga",
            "1X2",
            b["selection"],
            b["odds_taken"],
            round(1.0 / b["odds_taken"], 4),
            round(1.0 / b["odds_taken"], 4),
            20.0,
            b["hypothetical_stake_huf"],
            b["potential_payout_huf"],
            "PENDING",
            b["hypothesis"],
            f"Kísérleti OTP Bank Liga teszt #{b['event_code']}",
            "manual_audit",
            b["event_code"]
        ))
    conn.commit()
print("Mindkét meccs sikeresen rögzítve az adatbázisban!")
