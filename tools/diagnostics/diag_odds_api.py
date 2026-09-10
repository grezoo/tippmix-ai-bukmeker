import sys
sys.path.insert(0, ".")
from data_collectors.market_odds import MarketOddsCollector
import json

mc = MarketOddsCollector()
print("API kulcs:", mc.api_key[:12] + "...")
print("Cache utolso lekerese:", mc.cache.get("last_fetched", "SOHA"))
print("Cache merkozes szam:", len(mc.cache.get("sports_odds", [])))
print("Eddigi hivassok szama:", mc.cache.get("call_count", 0))
print()
print("Force frissites indul...")
mc.sync_the_odds_api(force=True)
print("Utana cache merkozes szam:", len(mc.cache.get("sports_odds", [])))
if mc.cache.get("sports_odds"):
    print("Elso Pinnacle merkozes:", mc.cache["sports_odds"][0])
