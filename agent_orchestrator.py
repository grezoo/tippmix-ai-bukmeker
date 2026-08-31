"""
Autonomous Master Orchestrator: Autonomous Bookmaker & Auditor Agent
"""
import time
from typing import Dict, Any, List
import config
from database.db import db
from data_collectors.szerencsejatek_api import szerencsejatek_api
from data_collectors.market_odds import market_odds_collector
from data_collectors.research_agent import research_agent
from data_collectors.esports_rng_tracker import esports_rng_tracker
from models.fair_odds_engine import fair_odds_engine
from strategy.value_finder import value_finder
from strategy.bankroll_manager import bankroll_manager
from auditor.settlement import settlement_engine
from auditor.performance_metrics import performance_auditor
from auditor.adaptive_learning import adaptive_learner

class AutonomousAgentOrchestrator:
    def __init__(self):
        pass

    def run_full_autonomous_cycle(self, risk_mode: str = "auto", auto_place_bets: bool = True) -> Dict[str, Any]:
        """
        Executes the end-to-end intelligent sports betting and auditing lifecycle:
        1. Settle previous pending bets & learn from outcomes
        2. Ingest live matches from Szerencsejatek.hu / Tippmix API
        3. Audit Bookmaker Blunders & Vig
        4. Calculate Bayesian Fair Odds (Dixon-Coles & Poisson)
        5. Scan for +EV Value Opportunities
        6. Batch NVIDIA Nemotron 550B AI reasoning on top opportunities
        7. Allocate dynamic Kelly bankroll & place virtual bets
        """
        cycle_log = []
        cycle_log.append("🚀 [CIKLUS INDÍTÁSA] Autonóm Kvantitatív Bukméker & Könyvvizsgáló Ügynök aktív.")

        # 1. Settle pending bets from previous runs
        settled_reports = settlement_engine.settle_pending_bets()
        if settled_reports:
            cycle_log.append(f"✅ [ELSZÁMOLÁS] {len(settled_reports)} korábbi virtuális fogadás kiértékelve.")
            for s in settled_reports:
                adaptive_learner.analyze_and_learn_from_settlement(s)
            adaptive_learner.run_adaptive_calibration()
            cycle_log.append("🧠 [ADAPTÍV TANULÁS] Siker- és hibafaktorok frissítve a tudásbázisban.")

        # 2. Fetch matches from Szerencsejatek.hu API
        matches = szerencsejatek_api.fetch_live_and_upcoming_matches()
        cycle_log.append(f"📡 [ADATGYŰJTÉS] {len(matches)} mérkőzés lekérve a Szerencsejáték kínálatából.")

        all_blunders = []
        all_opportunities = []
        bets_placed = []

        bankroll_state = db.get_current_bankroll_summary()
        current_risk_mode = bankroll_manager.determine_effective_risk_mode(bankroll_state) if risk_mode == "auto" else risk_mode
        min_ev = config.MIN_EV_THRESHOLD_MAP.get(current_risk_mode, 0.035)

        # Stage 1: Quantitative Scan across all matches
        for match in matches:
            db.upsert_match(match)
            sz_markets = match.get("markets", {})

            # Market Benchmark & Bookmaker Auditing
            bench_markets = market_odds_collector.fetch_market_benchmark(match)
            blunders = market_odds_collector.audit_bookmaker_discrepancies(match, sz_markets, bench_markets)
            for b in blunders:
                db.record_auditor_finding(b)
                all_blunders.append(b)

            # Record odds snapshot
            for m_type, odds_dict in sz_markets.items():
                for sel, o_val in odds_dict.items():
                    db.record_odds_snapshot({
                        "match_id": match["id"],
                        "bookmaker": "szerencsejatek",
                        "market_type": m_type,
                        "selection": sel,
                        "odds": o_val
                    })

            # Check RNG anomalies if simulated
            if match.get("match_type") == "esports_rng":
                rng_analysis = esports_rng_tracker.analyze_rng_anomalies(match)
                if rng_analysis.get("is_anomaly"):
                    db.record_auditor_finding({
                        "match_id": match["id"],
                        "finding_type": "RNG_ANOMALY",
                        "severity": "MEDIUM",
                        "description": rng_analysis.get("wave_recommendation", ""),
                        "discrepancy_data": rng_analysis
                    })

            # Statistical fair odds
            fast_research = {"qualitative_delta_home": 0.0, "match_type": match.get("match_type", "traditional")}
            fair_probs = fair_odds_engine.compute_fair_probabilities(match, fast_research, bench_markets)
            opps = value_finder.scan_for_value_bets(match, sz_markets, fair_probs, min_ev_threshold=min_ev)
            all_opportunities.extend(opps)

        cycle_log.append(f"🔍 [KÖNYVVIZSGÁLAT] {len(all_blunders)} bukmékeri anomália/árazási hiba feltárva.")
        cycle_log.append(f"🎯 [ÉRTÉKKERESŐ] {len(all_opportunities)} pozitív várható értékű (+EV) fogadási lehetőség azonosítva.")

        # Stage 2: Batch NVIDIA Nemotron 550B AI Analysis on Top Opportunities
        if all_opportunities:
            top_opportunities = sorted(all_opportunities, key=lambda x: x["ev_percentage"], reverse=True)[:5]
            if config.NVIDIA_API_KEY:
                research_agent.batch_analyze_opportunities(top_opportunities)
                cycle_log.append("🤖 [NVIDIA AI] Top tippek mélyelemzése és szakmai indoklása elkészült (Nemotron 550B).")

        # Stage 6: Autonomous Profit-Taking & Vault Skimming
        fresh_state = db.get_current_bankroll_summary()
        skim_result = bankroll_manager.check_and_execute_autonomous_profit_skim(fresh_state, all_opportunities)
        if skim_result.get("skim_executed"):
            cycle_log.append(f"🏦 [BIZTONSÁGI SZÉF] {skim_result['reason']}")

        # Stage 7: Stake Allocation & Virtual Bet Placement
        if auto_place_bets and all_opportunities:
            top_opportunities = sorted(all_opportunities, key=lambda x: x["ev_percentage"], reverse=True)[:4]
            
            for opp in top_opportunities:
                fresh_state = db.get_current_bankroll_summary()
                stake_calc = bankroll_manager.calculate_stake(
                    fresh_state,
                    opp["model_probability"],
                    opp["odds_taken"],
                    opp["ev_percentage"],
                    risk_mode=current_risk_mode
                )

                stake_huf = stake_calc["stake_huf"]
                if stake_huf >= 500.0:
                    bet_id = db.place_virtual_bet({
                        "match_id": opp["match_id"],
                        "event_code": opp.get("event_code", str(opp["match_id"]).replace("SZ_", "")),
                        "match_desc": opp["match_desc"],
                        "sport": opp["sport"],
                        "league": opp["league"],
                        "bet_market": opp["bet_market"],
                        "selection": opp["selection"],
                        "odds_taken": opp["odds_taken"],
                        "model_probability": opp["model_probability"],
                        "market_vig_free_prob": opp["market_vig_free_prob"],
                        "ev_percentage": opp["ev_percentage"],
                        "stake_huf": stake_huf,
                        "rationale": opp["rationale"],
                        "math_reasoning": opp["math_reasoning"],
                        "risk_mode": stake_calc["effective_mode"]
                    })
                    bets_placed.append({
                        "bet_id": bet_id,
                        "event_code": opp.get("event_code", str(opp["match_id"]).replace("SZ_", "")),
                        "match_desc": opp["match_desc"],
                        "selection": opp["selection"],
                        "odds": opp["odds_taken"],
                        "stake_huf": stake_huf,
                        "ev_percentage": opp["ev_percentage"]
                    })

            cycle_log.append(f"💰 [FOGADÁSOK] {len(bets_placed)} virtuális tét elhelyezve a Kelly-modell alapján.")

        audit = performance_auditor.compute_full_audit()
        cycle_log.append(f"📊 [EGYENLEG] Összes vagyon: {audit['total_net_worth_huf']:,.0f} Ft (🔒 Széf: {audit['vault_profit_huf']:,.0f} Ft | 🟢 Aktív: {audit['current_bankroll_huf']:,.0f} Ft) | ROI: {audit['roi_percentage']:+.2f}% | Kockázat: {current_risk_mode.upper()}")

        return {
            "cycle_log": cycle_log,
            "risk_mode": current_risk_mode,
            "opportunities_found": len(all_opportunities),
            "top_opportunities": all_opportunities[:8],
            "blunders_found": len(all_blunders),
            "blunders_list": all_blunders,
            "bets_placed": bets_placed,
            "audit_summary": audit
        }

orchestrator = AutonomousAgentOrchestrator()
