"""
End-to-End Factor Pipeline Verification Test
Tests FairOddsEngine, factor snapshots, CrossSportHedger, and slip construction.
"""
import sys
import io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from models.fair_odds_engine import FairOddsEngine
from strategy.value_finder import ValueFinder
from strategy.bankroll_manager import bankroll_manager
from strategy.cross_sport_hedger import cross_sport_hedger

def test_pipeline():
    engine = FairOddsEngine()
    finder = ValueFinder()

    # Match 1: Rainy match in high-draw league (Ligue 2)
    match_ligue2 = {
        "id": "SZ_12345",
        "event_code": "12345",
        "home_team": "Grenoble",
        "away_team": "Rodez",
        "league": "Ligue 2",
        "sport": "football",
        "weather": {"wind_speed_kmh": 44.0, "rain_mm_h": 6.0, "condition": "heavy rain"},
        "intel_report": {"injuries": [{"team": "Grenoble", "role": "striker", "status": "OUT"}]}
    }

    probs = engine.compute_fair_probabilities(match_ligue2)
    print("Match 1 Probs computed successfully!")
    print(f"1X2 Probs: {probs['1X2']}")
    print(f"Under 2.5 Prob: {probs['OverUnder_2.5']['Under']:.3f} vs Over 2.5 Prob: {probs['OverUnder_2.5']['Over']:.3f}")
    assert "factor_snapshot" in match_ligue2, "factor_snapshot missing from match"
    print(f"Cluster: {match_ligue2['factor_snapshot']['cluster']['cluster_type']}")
    print(f"Weather Active: {match_ligue2['factor_snapshot']['weather']['is_active']}")
    print(f"News Active: {match_ligue2['factor_snapshot']['news']['is_active']}")

    # Match 2: Handball Anchor
    handball_anchor = {
        "match_id": "SZ_55555",
        "event_code": "55555",
        "match_desc": "Telekom Veszprém vs Csurgó",
        "sport": "handball",
        "league": "Kézilabda NB1",
        "selection": "1",
        "odds_taken": 1.25,
        "model_probability": 0.85,
        "ev_percentage": 6.25,
        "stake_huf": 3000.0
    }

    # Match 3: High EV Football pick
    football_pick = {
        "match_id": "SZ_12345",
        "event_code": "12345",
        "match_desc": "Grenoble vs Rodez",
        "sport": "football",
        "league": "Ligue 2",
        "selection": "X",
        "odds_taken": 3.40,
        "model_probability": 0.35,
        "ev_percentage": 19.0,
        "stake_huf": 1500.0
    }

    candidates = [handball_anchor, football_pick]
    bankroll_state = {"active_bankroll_huf": 100000.0, "drawdown_percentage": 3.0, "roi_percentage": 5.0}

    strategy = bankroll_manager.determine_slip_strategy(bankroll_state, candidates)
    print("Slip Strategy determined:")
    print(f"Type: {strategy['strategy_type']}, Badge: {strategy['badge']}")
    assert strategy["strategy_type"] == "CROSS_SPORT_HEDGED", f"Expected CROSS_SPORT_HEDGED, got {strategy['strategy_type']}"
    print(f"Instruction: {strategy['cashier_instruction']}")
    print(f"Reasoning: {strategy['reasoning']}")
    print("\nALL PIPELINE TESTS PASSED!")

if __name__ == "__main__":
    test_pipeline()
