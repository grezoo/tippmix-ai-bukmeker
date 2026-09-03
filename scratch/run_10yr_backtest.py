import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

sys.path.append(r"C:\Users\grezo\.gemini\antigravity\scratch\autonomous_betting_agent")
from backtesting.historical_backtester import historical_backtester

print("========================================================================")
print("🚀 10 ÉVES TÖRTÉNETI VISSZATESZTELÉS INDÍTÁSA (VALÓS EURÓPAI TOPLIGÁK)")
print("========================================================================")
print("Adatforrás: football-data.co.uk (Premier League, La Liga, Serie A, Bundesliga, Ligue 1)")
print("Bukmékeri benchmark: Valós Pinnacle záró oddsok (vig-mentesített esélyek)")
print("Fogadási modell: +3.5% feletti várható érték (+EV) & 0.25x Tört-Kelly tétméretezés\n")

# Run backtest for 10 seasons across top 5 leagues
res = historical_backtester.run_backtest(
    selected_leagues=["E0", "SP1", "D1", "I1", "F1"],
    selected_seasons=["2425", "2324", "2223", "2122", "2021", "1920", "1819", "1718", "1617", "1516"]
)

print(f"✅ Elemzett mérkőzések száma: {res['total_matches_analyzed']:,} db")
print(f"✅ Megjátszott +EV fogadások száma: {res['total_bets_placed']:,} db")
print(f"💰 Induló tőke: {res['starting_bankroll_huf']:,.0f} Ft")
print(f"💰 Végső egyenleg: {res['final_bankroll_huf']:,.0f} Ft")
print(f"📈 Tiszta Profit / Veszteség: {res['total_profit_loss_huf']:+,.0f} Ft")
print(f"🏆 Megtérülés (ROI): {res['roi_percentage']:+.2f}%")
print(f"📊 Yield (Profit / Megforgatott tét): {res['yield_percentage']:+.2f}%")
print(f"🎯 Nyerési arány: {res['win_rate_percentage']:.1f}% ({res['won_count']} nyertes / {res['lost_count']} vesztes)")
print(f"🛡️ Maximális tőkevisszaesés (Max Drawdown): {res['max_drawdown_percentage']:.1f}%")
print(f"🔥 Leghosszabb nyerő széria: {res['max_win_streak']} meccs")
print(f"❄️ Leghosszabb vesztő széria: {res['max_loss_streak']} meccs")

print("\n--- SZEZONONKÉNTI PROFIT LEBONTÁS ---")
for s_name, s_profit in sorted(res['season_pnl_breakdown'].items()):
    bar = "🟩" * int(max(0, s_profit) / 10000) if s_profit > 0 else "🟥"
    print(f"   📅 {s_name}: {s_profit:+12,.0f} Ft {bar}")
