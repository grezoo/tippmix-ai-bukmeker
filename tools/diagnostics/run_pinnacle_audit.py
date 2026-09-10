"""
Rock-Hard Pinnacle vs. Tippmix CLV Arbitrazs Motor
Egyetlen futassal, takarekos API hasznalat (force=True csak 1x, utana cache).
"""
import sys, json
from pathlib import Path
sys.path.insert(0, ".")

# Cache torles hogy friss adatot kerjunk az uj kulccsal
cache_path = Path("database/the_odds_api_cache.json")
if cache_path.exists():
    cache_path.write_text(json.dumps({"last_fetched": None, "sports_odds": [], "call_count": 0}))

from data_collectors.szerencsejatek_api import SzerencsejatekCollector
from data_collectors.market_odds import MarketOddsCollector

BANKROLL = 100000.0
MIN_EDGE_PCT = 4.0

# --- 1. Tippmix elo kinalat ---
sc = SzerencsejatekCollector()
szrt = sc.fetch_live_and_upcoming_matches(max_pages=3)
football = [m for m in szrt if m.get("sport") == "football"]

# --- 2. Pinnacle szinkron (force=True - csak most egyszer!) ---
mc = MarketOddsCollector()
mc.sync_the_odds_api(force=True)
pin_cache = mc.cache.get("sports_odds", [])
quota_used = mc.cache.get("call_count", 0)

# --- 3. Meccsenket osszehasonlitas ---
results = []
no_pin_match = []

for m in football:
    o1x = m.get("markets", {}).get("1X2", {})
    if not o1x:
        continue

    benchmark = mc.fetch_market_benchmark(m)
    has_pin = benchmark and "1X2" in benchmark

    sz_1x2 = o1x
    bench_1x2 = benchmark.get("1X2", {}) if has_pin else {}

    for sel in ["1", "X", "2"]:
        sz_val = sz_1x2.get(sel, 0.0)
        bench_val = bench_1x2.get(sel, 0.0)
        if sz_val <= 0:
            continue
        if not bench_val or bench_val <= 0:
            # Pinnacle nem talalt egyezest - belso fair ods
            continue
        if sz_val < 1.30 or sz_val > 3.50:
            continue
        edge = (sz_val - bench_val) / bench_val * 100.0
        if edge < MIN_EDGE_PCT:
            continue
        p_win = 1.0 / bench_val
        b = sz_val - 1.0
        q = 1.0 - p_win
        raw_k = max(0.0, (p_win * b - q) / b) if b > 0 else 0.0
        stake = max(500, round(BANKROLL * min(0.035, raw_k * 0.25)))
        results.append({
            "code": str(m.get("event_code", m.get("id", "?"))),
            "match": f"{m.get('home_team','?')} - {m.get('away_team','?')}",
            "sel": sel,
            "sz": round(sz_val, 2),
            "bench": round(bench_val, 2),
            "edge": round(edge, 1),
            "stake": stake,
            "profit": round(stake * (sz_val - 1.0)),
        })
    
    if not has_pin:
        no_pin_match.append(f"{m.get('home_team','?')} - {m.get('away_team','?')}")

results.sort(key=lambda x: x["edge"], reverse=True)

print()
print("=" * 96)
print("   PINNACLE vs. TIPPMIX  --  ROCK-HARD CLV ARBITRAZS MOTOR")
print("=" * 96)
print(f"   Tippmix: {len(football)} futball meccsel  |  Pinnacle cache: {len(pin_cache)} db  |  Kvota felhasznalva: {quota_used} req")
print(f"   Szures: >{MIN_EDGE_PCT}% EV | odds 1.30-3.50 | Bankroll: {int(BANKROLL):,} Ft | 0.25x Kelly")
print("=" * 96)

if results:
    print(f"  {'5J-Kod':<10} {'Merkozes':<34} {'Tip':^4} {'Tippmix':>7} {'Fair':>7} {'Elony':>7} {'Tet':>8} {'Var.Profit':>11}")
    print("  " + "-" * 94)
    for r in results:
        c = r["code"][:9].ljust(10)
        mn = r["match"][:32].ljust(34)
        st = r["sel"].center(4)
        ed = f"+{r['edge']}%"
        print(f"  {c} {mn} {st} {r['sz']:>7} {r['bench']:>7} {ed:>7}  {r['stake']:>5} Ft  +{r['profit']:>6} Ft")
    print("=" * 96)
    total_stake = sum(r["stake"] for r in results)
    total_exp = sum(r["profit"] for r in results)
    print(f"  OSSZESEN: {len(results)} ajanlat | Tet: {total_stake:,} Ft | Varható profit: +{total_exp:,} Ft")
else:
    print("  MA NINCS PINNACLE ALAPU +EV AJANLAT A FUTBALL PIACOKON.")
    print()
    print("  Aktualis Tippmix futball kinalat (Pinnacle benchmark-al):")
    print(f"  {'Kod':<10} {'Merkozes':<34} {'1':>5} {'X':>5} {'2':>5}  {'Fair1':>6} {'FairX':>6} {'Fair2':>6}  Pin?")
    print("  " + "-" * 88)
    for m in football:
        code = str(m.get("event_code","?"))[:9].ljust(10)
        mn = f"{m.get('home_team','?')} - {m.get('away_team','?')}"[:32].ljust(34)
        o1x = m.get("markets",{}).get("1X2",{})
        o1 = str(o1x.get("1","-"))
        ox = str(o1x.get("X","-"))
        o2 = str(o1x.get("2","-"))
        bench = mc.fetch_market_benchmark(m)
        b1x2 = bench.get("1X2",{}) if bench else {}
        f1 = str(round(b1x2.get("1",0),2)) if b1x2.get("1") else "-"
        fx = str(round(b1x2.get("X",0),2)) if b1x2.get("X") else "-"
        f2 = str(round(b1x2.get("2",0),2)) if b1x2.get("2") else "-"
        pin_yn = "IGEN" if b1x2 and any(b1x2.get(k,0) > 0 for k in ["1","X","2"]) else "nem"
        print(f"  {code} {mn} {o1:>5} {ox:>5} {o2:>5}  {f1:>6} {fx:>6} {f2:>6}  {pin_yn}")

print("=" * 96)
