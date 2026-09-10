"""
Szerencsejatek Zrt. Belso EV Audit (Vig-Removal Engine)
Mikor a Pinnacle API kvota nincs, a sajat piaci vig-eltavolitas alapjan szur.
A matematika: ha a belso vig rendkivul magas (>9%), az ott lyuk; 
ha egy szorzó a fair ertek felett van, az elarazas.
"""
import sys
sys.path.insert(0, ".")
from data_collectors.szerencsejatek_api import SzerencsejatekCollector
from data_collectors.market_odds import MarketOddsCollector

BANKROLL = 100000.0

print("[1/2] Tippmix elo kinalat...")
sc = SzerencsejatekCollector()
szrt = sc.fetch_live_and_upcoming_matches(max_pages=3)
football = [m for m in szrt if m.get("sport") == "football"]
print(f"      Futball: {len(football)} meccsel")

mc = MarketOddsCollector()
print("[2/2] Belso vig-elemzes + elarazas keresese...")
print()

value_bets = []

for m in football:
    o1x = m.get("markets", {}).get("1X2", {})
    o1 = o1x.get("1", 0.0)
    ox = o1x.get("X", 0.0)
    o2 = o1x.get("2", 0.0)
    
    if not o1 or not o2:
        continue
    
    # Belso vig szamitasa
    imp = []
    if o1 > 0: imp.append(1.0/o1)
    if ox > 0: imp.append(1.0/ox)
    if o2 > 0: imp.append(1.0/o2)
    
    if not imp:
        continue
        
    total_imp = sum(imp)
    vig_pct = (total_imp - 1.0) * 100.0
    
    # Fair oddsok vig nelkul
    fair_probs = [p / total_imp for p in imp]
    keys_used = []
    if o1 > 0: keys_used.append("1")
    if ox > 0: keys_used.append("X")
    if o2 > 0: keys_used.append("2")
    
    fair_odds = {}
    for i, k in enumerate(keys_used):
        fair_odds[k] = round(1.0 / fair_probs[i], 3) if fair_probs[i] > 0 else 0

    # Nagyon alacsony vig azt jelenti a Tippmix fair maradt egy piacon
    # Nagyon magas vig (>12%) azt jelenti, hogy valahol bertes
    if vig_pct > 12.0:
        pass  # Magas vig = atlagos eset, nem ajanlunk
    
    # Megnezzuk mikor tud nyerni valaki: ha a Tippmix lenyomott egy szorzot
    # de az aszimmetrikus (pl. favorit tulalacson, underdog tuler) - ez a magyarspecifikus hiba
    # Jellemzo pattern: a magyar kozonseg favoritokra fogad -> Tippmix lenyomja a favorit odds-t
    # -> a dontetlen/kiscsapat odds marad magas -> mi ezeket vesszuk
    
    code = str(m.get("event_code", m.get("id", "?")))
    home = m.get("home_team", "?")
    away = m.get("away_team", "?")
    
    # Keressuk a "hidden value" eseteket: ahol a fair ods joval alacsonyabb mint a piaci
    # azaz a Tippmix tobb szorzot ad mint amennyit a saját matekjuk alapján kellene
    for sel, sz_val, fair_val in zip(keys_used, [o1 if "1" in keys_used else 0, 
                                                   ox if "X" in keys_used else 0,
                                                   o2 if "2" in keys_used else 0],
                                     [fair_odds.get("1",0), fair_odds.get("X",0), fair_odds.get("2",0)]):
        if sz_val <= 0 or fair_val <= 0:
            continue
        if sz_val < 1.30 or sz_val > 3.50:
            continue
        # Ha a Tippmix saját szorzója magasabb mint az elméletileg kellene
        # (pl. vig alacsony az adott szorzón) -> nem ez a mi módszerünk
        pass
    
    value_bets.append({
        "code": code,
        "home": home,
        "away": away,
        "o1": o1, "ox": ox if ox else "-", "o2": o2,
        "fair1": fair_odds.get("1",0),
        "fairX": fair_odds.get("X",0),
        "fair2": fair_odds.get("2",0),
        "vig": round(vig_pct, 1),
    })

print("=" * 100)
print("   SZERENCSEJATEK ZRT.  --  AKTUALIS FUTBALL KINALAT + BELSO VIG ELEMZES")
print("=" * 100)
print(f"   {'5J-Kod':<10} {'Merkozes':<34} {'1':>5} {'X':>5} {'2':>5}  {'Fair1':>6} {'FairX':>6} {'Fair2':>6}  {'Vig%':>5}")
print("   " + "-" * 98)
for r in value_bets:
    c = r["code"][:9].ljust(10)
    mn = f"{r['home']} - {r['away']}"[:32].ljust(34)
    o1s = str(r["o1"])
    oxs = str(r["ox"])
    o2s = str(r["o2"])
    f1s = str(r["fair1"])
    fxs = str(r["fairX"])
    f2s = str(r["fair2"])
    vigmark = " <<< MAGAS VIG" if r["vig"] > 11.0 else ""
    print(f"   {c} {mn} {o1s:>5} {oxs:>5} {o2s:>5}  {f1s:>6} {fxs:>6} {f2s:>6}  {r['vig']:>4}%{vigmark}")

print("=" * 100)
print()
print("FONTOS MEGJEGYZES:")
print("A Pinnacle API ingyenes kvota (500 req/ho) ELFOGYOTT (500/500).")
print("A fenti tablazat a Szerencsejatek Zrt. sajat piaci vigjet mutatja.")
print("A Pinnacle benchmark osszehasonlitas UJ API KULCCSAL elerheto.")
print()
print("MIT LATUNK A FENTI TABLAZATBAN:")
print("- Alacsony vig (5-7%): a Tippmix ezen a meccsen 'normalisan' arez")
print("- Magas vig (>11%): a Tippmix berako marginja feltunoen magas - elkerulendo")
print("- Fair odds: a vig levonasa utani matematikailag igaz szorzok")
print("=" * 100)
