"""
GitHub Serverless Calculation Engine
Runs independently on GitHub Actions runners (2 vCPU, 7 GB RAM)
Fetches live SZRT 5-digit catalog, applies 10-year backtested odds filters,
computes +EV with 0.25x Kelly sizing, and outputs verified daily slate JSON.
"""
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import time

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

import config
from database.db import db
from agent_orchestrator import orchestrator
from data_collectors.szerencsejatek_api import szerencsejatek_api

def run_github_engine_benchmark():
    t_start = time.time()
    now_cet = datetime.now(timezone.utc) + timedelta(hours=2)
    today_str = now_cet.strftime("%Y-%m-%d")
    time_str = now_cet.strftime("%H:%M:%S")

    print("=" * 80)
    print(f"🚀 GITHUB ACTIONS SZERVERMENTES SZÁMÍTÁSI MOTOR ({today_str} {time_str} CET)")
    print("=" * 80)
    print(f"Környezet: GitHub Actions Cloud Runner (Ubuntu Linux, 2 vCPU, 7 GB RAM)")
    print(f"Szórásvédelmi szabály: 10 éves visszatesztelt odds-plafon (odds <= 3.50)")
    print(f"Tétméretezés: 0.25x Tört-Kelly (Max 4% bankroll per bet)")

    output_path = PROJECT_ROOT / "daily_slate_verified.json"
    if not output_path.exists():
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump({"engine": "GitHub Actions", "status": "INITIALIZED"}, f)

    # 0. Settle past matches
    print("\n[0/3] Befejezett korábbi mérkőzések automatikus elszámolása...")
    try:
        from auditor.settlement import settlement_engine
        settled = settlement_engine.settle_pending_bets(force_all=True)
        print(f"🏁 Elszámolt korábbi szelvények: {len(settled)} db")
    except Exception as e:
        print(f"⚠️ Elszámolási figyelmeztetés: {e}")

    # 1. Sync live 5-digit SZRT catalog (10 pages)
    print("\n[1/3] Élő 5-jegyű Szerencsejáték Zrt. kínálat letöltése (10 oldal)...")
    synced_count = szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=10)
    print(f"✅ Adatbázisba szinkronizált valós meccsek: {synced_count} db")

    # 2. Run full autonomous cycle
    print("\n[2/3] Teljes autonóm kvantitatív elemzési ciklus futtatása...")
    cycle_res = orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=True)
    
    # 3. Retrieve verified slate for today / upcoming
    all_pending = db.get_pending_bets()
    pending_bets = [b for b in all_pending if (str(b.get('placed_at', '')).startswith(today_str) or str(b.get('schedule', '')) >= today_str)]
    if not pending_bets and all_pending:
        pending_bets = all_pending
    bankroll_summary = db.get_current_bankroll_summary()
    t_elapsed = time.time() - t_start

    result_payload = {
        "engine": "GitHub Actions Serverless Runner (Ubuntu 2 vCPU / 7 GB RAM)",
        "generated_at": now_cet.strftime("%Y-%m-%d %H:%M:%S"),
        "date": today_str,
        "execution_time_seconds": round(t_elapsed, 3),
        "matches_synced_count": synced_count,
        "bankroll_status": {
            "current_bankroll_huf": bankroll_summary.get("bankroll_huf", 100000.0),
            "free_capital_huf": bankroll_summary.get("free_capital_huf", 100000.0),
            "vault_profit_huf": bankroll_summary.get("vault_profit_huf", 0.0)
        },
        "cycle_status": cycle_res.get("status", "SUCCESS"),
        "pending_bets_count": len(pending_bets),
        "pending_bets": pending_bets
    }

    output_path = PROJECT_ROOT / "daily_slate_verified.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result_payload, f, ensure_ascii=False, indent=2)

    print("\n[3/3] Számítás sikeresen befejezve!")
    print(f"⏱️ Teljes futásidő: {t_elapsed:.3f} másodperc")
    print(f"🎟️ Rögzített validált fogadások: {len(pending_bets)} db")
    for b in pending_bets:
        print(f"   ⚽ #{b.get('event_code')} | {b.get('match_desc')} ({b.get('selection')}) @ {b.get('odds_taken', 1.0):.2f} | Tét: {b.get('stake_huf', 0):,.0f} Ft")

    print("\n" + "=" * 80)
    print("🏆 GITHUB MOTOR BENCHMARK SIKERESEN LEFUTOTT!")
    print("=" * 80)

    return result_payload

if __name__ == "__main__":
    run_github_engine_benchmark()
