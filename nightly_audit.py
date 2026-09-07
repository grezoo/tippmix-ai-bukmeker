"""
EJSZAKAI AUTOMATIKUS PINNACLE vs. TIPPMIX AUDIT
Eredmeny: exports/nightly_report_YYYY-MM-DD.txt
"""
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_collectors.szerencsejatek_api import SzerencsejatekCollector
from data_collectors.market_odds import MarketOddsCollector

BANKROLL = 100000.0
MIN_EDGE_PCT = 4.0
TODAY = datetime.now().strftime("%Y-%m-%d")
REPORT_PATH = Path("exports") / f"nightly_report_{TODAY}.txt"
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

lines = []
def log(msg=""):
    print(msg)
    lines.append(msg)

log("=" * 96)
log(f"  TIPPMIX vs. PINNACLE  --  EJSZAKAI AUDIT  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
log("=" * 96)

# 1. Tippmix teljes kinalat
sc = SzerencsejatekCollector()
szrt = sc.fetch_live_and_upcoming_matches(max_pages=5)
active_leagues = list(set(m.get("league", "") for m in szrt if m.get("league")))
active_sports  = list(set(m.get("sport", "")  for m in szrt if m.get("sport")))
log(f"  Tippmix: {len(szrt)} esemeny | {len(active_leagues)} liga | Sportok: {', '.join(sorted(active_sports))}")

# 2. Pinnacle szinkron - CSAK az aznapi Tippmix ligakhoz tartozo Odds API kulcsok
mc = MarketOddsCollector()
mc.sync_the_odds_api(force=True, szrt_leagues=active_leagues)
pin_cache = mc.cache.get("sports_odds", [])
quota_left = mc.cache.get("quota_remaining", "?")
calls_this_run = mc.cache.get("call_count", "?")
log(f"  Odds API: {len(pin_cache)} Pinnacle meccsel | Kvota maradt: {quota_left} req")
log("=" * 96)

# 3. EV audit minden sportra
all_results = []
for m in szrt:
    if m.get("sport") == "esports":
        continue  # Pinnacle nem fedez e-sportot
    m_markets = m.get("markets", {})
    if "1X2" not in m_markets:
        continue
    benchmark = mc.fetch_market_benchmark(m)
    if not benchmark or "1X2" not in benchmark:
        continue
    sz_1x2 = m_markets["1X2"]
    bench_1x2 = benchmark["1X2"]
    for sel in ["1", "X", "2"]:
        sz_val  = float(sz_1x2.get(sel) or 0)
        bench_val = float(bench_1x2.get(sel) or 0)
        if sz_val <= 0 or bench_val <= 0:
            continue
        if sz_val < 1.25 or sz_val > 4.00:
            continue
        edge = (sz_val - bench_val) / bench_val * 100.0
        if edge < MIN_EDGE_PCT:
            continue
        p_win = 1.0 / bench_val
        b = sz_val - 1.0
        q = 1.0 - p_win
        raw_k = max(0.0, (p_win * b - q) / b) if b > 0 else 0.0
        stake = max(500, round(BANKROLL * min(0.035, raw_k * 0.25)))
        all_results.append({
            "sport":  m.get("sport", "?"),
            "league": m.get("league", "?"),
            "code":   str(m.get("event_code", m.get("id", "?"))),
            "match":  f"{m.get('home_team','?')} - {m.get('away_team','?')}",
            "sel":    sel,
            "sz":     round(sz_val, 2),
            "bench":  round(bench_val, 2),
            "edge":   round(edge, 1),
            "stake":  stake,
            "profit": round(stake * (sz_val - 1.0)),
        })

all_results.sort(key=lambda x: (-x["edge"], x["sport"]))

if all_results:
    log(f"  +EV AJANLATOK (>{MIN_EDGE_PCT}% EV, odds 1.25-4.00, 0.25x Kelly):")
    log()
    cur_league = None
    for r in all_results:
        if r["league"] != cur_league:
            cur_league = r["league"]
            log(f"  [{r['sport'].upper()}] {r['league']}")
        c  = r["code"][:9].ljust(10)
        mn = r["match"][:30].ljust(32)
        st = r["sel"].center(4)
        ed = f"+{r['edge']}%"
        log(f"    {c} {mn} {st} {r['sz']:>6} (fair:{r['bench']:>5}) {ed:>7}  {r['stake']:>5} Ft  +{r['profit']:>5} Ft varhat")
    log()
    log(f"  OSSZESEN: {len(all_results)} ajanlat | Varható profit: +{sum(r['profit'] for r in all_results):,} Ft")
else:
    log(f"  Ma nincs {MIN_EDGE_PCT}%+ EV ajanlat.")
    log()
    # Teljes kinalat tablazat
    log(f"  {'Kod':<10} {'Liga':<22} {'Merkozes':<30} {'1':>5} {'X':>5} {'2':>5}  Pin?")
    log("  " + "-" * 84)
    for m in szrt:
        if m.get("sport") == "esports":
            continue
        code = str(m.get("event_code","?"))[:9].ljust(10)
        lig  = str(m.get("league","?"))[:20].ljust(22)
        mn   = f"{m.get('home_team','?')} - {m.get('away_team','?')}"[:28].ljust(30)
        o1x  = m.get("markets",{}).get("1X2",{})
        o1   = str(o1x.get("1","-"))
        ox   = str(o1x.get("X","-"))
        o2   = str(o1x.get("2","-"))
        b    = mc.fetch_market_benchmark(m)
        pin  = "IGEN" if b and "1X2" in b else "nem"
        log(f"  {code} {lig} {mn} {o1:>5} {ox:>5} {o2:>5}  {pin}")

log()
log(f"  Riport: {REPORT_PATH}")
log("=" * 96)

REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
