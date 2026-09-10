import sys
sys.stdout.reconfigure(encoding="utf-8")
from database.db import db

bets = db.get_all_bets(limit=4)
for b in bets:
    print(f"Mérkőzés: {b['match_desc']} ({b['selection']})")
    print(f"NVIDIA Nemotron Indoklás: \"{b['rationale']}\"")
    print(f"Tét: {b['stake_huf']:,.0f} Ft | Odds: {b['odds_taken']}")
    print("-" * 50)
