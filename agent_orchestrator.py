"""
Autonomous Bookmaker and Quantitative Multi-Model AI Orchestrator
Coordinates Quantitative Scanning, Multi-Variable Ranking (Diamond/Gold/Silver), Multi-Model Council, & Execution.
"""
from datetime import datetime, timezone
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
from strategy.formula_library import formula_library
from strategy.rank_engine import rank_engine
from auditor.performance_metrics import performance_auditor

class AgentOrchestrator:
    def __init__(self):
        pass

    def run_full_autonomous_cycle(self, risk_mode: str = "auto", auto_place_bets: bool = False) -> Dict[str, Any]:
        """
        Executes the Daily Quantitative Cycle:
        1. Scans Szerencsejáték.hu matches.
        2. Filters for terminal minKotes eligibility and mathematical +EV.
        3. Ranks matches multi-variably (Diamond, Gold, Silver, Bronze).
        4. Google Gemini Autonomous Agent evaluates & validates the top package.
        5. Places & cements the official Daily ranked tickets.
        """
        cycle_log = []
        cycle_log.append(f"⏱️ [CIKLUS INDÍTVA] Időbélyeg: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        # Stage 0: Automatikus elszámolás (befejezett, korábbi meccsek lezárása)
        try:
            from auditor.settlement import settlement_engine
            settled = settlement_engine.settle_pending_bets(force_all=True)
            if settled:
                cycle_log.append(f"🏁 [AUTOMATIKUS ELSZÁMOLÁS] {len(settled)} db befejezett korábbi szelvény lezárva és a nyeremények jóváírva.")
        except Exception as e:
            cycle_log.append(f"⚠️ [ELSZÁMOLÁSI MEGJEGYZÉS] {e}")

        # Stage 1: Live Scraping from Szerencsejáték.hu
        matches = szerencsejatek_api.fetch_live_and_upcoming_matches()
        cycle_log.append(f"📡 [SZERENCSEJÁTÉK API] {len(matches)} élő esemény sikeresen beolvasva.")

        # Stage 1.5: Kvótatakarékos Pinnacle szinkronizáció CSAK a kínálatban lévő ligákra
        active_leagues = list(set(m.get("league", "") for m in matches if m.get("league")))
        market_odds_collector.sync_the_odds_api(force=False, szrt_leagues=active_leagues)
        quota_left = market_odds_collector.cache.get("quota_remaining", "?")
        cycle_log.append(f"⚡ [PINNACLE CLV BENCHMARK] {len(market_odds_collector.cache.get('sports_odds', []))} meccs a benchmarkban ({len(active_leagues)} aktív liga). Kvóta: {quota_left} req.")

        all_blunders = []
        all_opportunities = []
        bets_placed = []

        bankroll_state = db.get_current_bankroll_summary()
        current_risk_mode = bankroll_manager.determine_effective_risk_mode(bankroll_state) if risk_mode == "auto" else risk_mode
        min_ev = config.MIN_EV_THRESHOLD_MAP.get(current_risk_mode, 0.035)

        # Quantitative Evaluation per match
        for match in matches:
            db.upsert_match(match)
            sz_markets = match.get("markets", {})

            # Market Benchmark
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

            # Check RNG anomalies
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

            # Compute Statistical Fair Odds
            fast_research = {"qualitative_delta_home": 0.0, "match_type": match.get("match_type", "traditional")}
            fair_probs = fair_odds_engine.compute_fair_probabilities(match, fast_research, bench_markets)
            opps = value_finder.scan_for_value_bets(match, sz_markets, fair_probs, bench_markets=bench_markets, min_ev_threshold=min_ev)
            
            # Filter by Terminal minKotes eligibility
            valid_opps = [o for o in opps if formula_library.validate_terminal_minkotes(match, "SYSTEM_3_4")]
            all_opportunities.extend(valid_opps)

        cycle_log.append(f"🔍 [KÖNYVVIZSGÁLAT] {len(all_blunders)} piaci anomália feltárva.")
        cycle_log.append(f"🎯 [ÉRTÉKKERESŐ] {len(all_opportunities)} terminál-kompatibilis +EV lehetőség azonosítva.")

        # Stage 2: Multi-Variable AI Ranking & Classification (Diamond / Gold / Silver)
        ranked_opportunities = rank_engine.rank_and_classify_opportunities(all_opportunities)
        diamonds = sum(1 for o in ranked_opportunities if o.get("rank_tier") == "DIAMOND")
        golds = sum(1 for o in ranked_opportunities if o.get("rank_tier") == "GOLD")
        cycle_log.append(f"💎 [AI RANGSOROLÁS] {diamonds} db Gyémánt, {golds} db Arany fokozatú meccs beazonosítva.")

        # Log active dynamic calibrations if any
        calibrated_opps = [o for o in ranked_opportunities if o.get("league_multiplier", 1.0) != 1.0]
        if calibrated_opps:
            cal_summary = ", ".join(f"{o.get('league')}: {o.get('league_multiplier')}x" for o in calibrated_opps[:3])
            cycle_log.append(f"📈 [ADAPTÍV LIGASÚLYOZÁS] Kalibrált ligák a kínálatban: {cal_summary}")

        # Stage 3: Google Gemini Autonomous Dealmaker Agent Validation
        # Laci Mesterlövész Szűrő: Kizárólag Gyémánt és Arany, legalább +6.0% kalibrált EV-vel
        proven_opportunities = [o for o in ranked_opportunities if o.get("rank_tier") in ("DIAMOND", "GOLD") and o.get("calibrated_ev", o.get("ev_percentage", 0)) >= 6.0]
        
        council_decision = {"approved_tickets": proven_opportunities, "strategy": "VALUE_PORTFOLIO"}
        if proven_opportunities:
            try:
                council_decision = research_agent.evaluate_and_orchestrate_daily_tickets(proven_opportunities, bankroll_state)
                appr_count = len(council_decision.get("approved_tickets", []))
                status = council_decision.get("council_status", "VALIDATED")
                cycle_log.append(f"👑 [DÖNTÉSHOZÓ KONSZÍLIUM ({status})] {appr_count} db meccs jóváhagyva a portfólióba.")
                if council_decision.get("ai_learning_critique"):
                    cycle_log.append(f"🧠 [TUDÁSBÁZIS-SZŰRÉS] {council_decision['ai_learning_critique']}")
                if council_decision.get("rejected_matches"):
                    for rej in council_decision["rejected_matches"]:
                        cycle_log.append(f"🛑 [VÉTÓ] Meccs {rej.get('match_id')}: {rej.get('veto_reason')}")
            except Exception as e:
                cycle_log.append(f"⚠️ [AGENT FALLBACK] Helyi matematikai döntéshozó aktiválva: {e}")
        else:
            cycle_log.append("🛡️ [TŐKEVÉDELEM] Ma nem találtunk valódi matematikai előnyű (+EV) meccset a piacon. 0 szelvény javasolt, a tőke a Széfben marad.")

        # Stage 4: Autonomous Profit-Taking & Vault Skimming
        fresh_state = db.get_current_bankroll_summary()
        skim_result = bankroll_manager.check_and_execute_autonomous_profit_skim(fresh_state, ranked_opportunities)
        if skim_result.get("skim_executed"):
            cycle_log.append(f"🏦 [BIZTONSÁGI SZÉF] {skim_result['reason']}")

        # Stage 5: Deduplication & Cementing (Strict 1:1 Identity with Daily Offer)
        existing_pending = db.get_pending_bets()
        today_date_str = datetime.now().strftime("%Y-%m-%d")
        today_pending = [b for b in existing_pending if (str(b.get("placed_at", "")).startswith(today_date_str) or str(b.get("schedule", "")).startswith(today_date_str))]
        
        if today_pending:
            cycle_log.append(f"🔒 [NAPI SZELVÉNY ZÁROLVA] A mai ({today_date_str}) {len(today_pending)} db hivatalos szelvény már rögzítve van az adatbázisban, napközben nincs új tétrakás.")
        elif auto_place_bets and council_decision.get("approved_tickets"):
            approved = council_decision["approved_tickets"]
            existing_match_ids = set(b["match_id"] for b in existing_pending)

            for opp in approved:
                if opp["match_id"] in existing_match_ids:
                    continue

                fresh_state = db.get_current_bankroll_summary()
                active_bankroll = fresh_state.get("active_bankroll_huf", 100000.0)

                stake_calc = formula_library.calculate_cppi_fractional_kelly(
                    active_bankroll=active_bankroll,
                    model_prob=opp["model_probability"],
                    odds=opp["odds_taken"],
                    kelly_fraction=config.KELLY_FRACTION_MAP.get(current_risk_mode, 0.25),
                    league=opp.get("league", "Global"),
                    market=opp.get("bet_market", "1X2")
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
                        "rationale": opp.get("rationale", "Kvantitatív értékfogadás."),
                        "math_reasoning": f"{opp.get('tier_badge', 'Értékfogadás')} | +{opp.get('calibrated_ev', opp['ev_percentage']):.1f}% EV" + (f" (Ligasúly: {opp['league_multiplier']:.2f}x)" if opp.get("league_multiplier", 1.0) != 1.0 else ""),
                        "risk_mode": current_risk_mode
                    })
                    existing_match_ids.add(opp["match_id"])
                    bets_placed.append({
                        "bet_id": bet_id,
                        "event_code": opp.get("event_code", str(opp["match_id"]).replace("SZ_", "")),
                        "match_desc": opp["match_desc"],
                        "selection": opp["selection"],
                        "odds": opp["odds_taken"],
                        "stake_huf": stake_huf,
                        "ev_percentage": opp["ev_percentage"],
                        "tier": opp.get("rank_tier", "DIAMOND")
                    })

            cycle_log.append(f"💰 [SZELVÉNY ZÁROLVA] {len(bets_placed)} db rangsorolt szelvény bejegyezve mára.")

        audit = performance_auditor.compute_full_audit()
        cycle_log.append(f"📊 [EGYENLEG] Összes vagyon: {audit['total_net_worth_huf']:,.0f} Ft (🔒 Széf: {audit['vault_profit_huf']:,.0f} Ft | 🟢 Aktív: {audit['current_bankroll_huf']:,.0f} Ft) | ROI: {audit['roi_percentage']:+.2f}%")

        return {
            "cycle_log": cycle_log,
            "risk_mode": current_risk_mode,
            "bets_placed": bets_placed,
            "top_opportunities": ranked_opportunities[:6],
            "strategy": council_decision.get("strategy", "SYSTEM_3_4"),
            "audit_summary": audit
        }

orchestrator = AgentOrchestrator()
