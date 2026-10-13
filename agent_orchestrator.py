"""
Autonomous Bookmaker and Quantitative Multi-Model AI Orchestrator
Coordinates Quantitative Scanning, Multi-Variable Ranking (Diamond/Gold/Silver), Multi-Model Council, & Execution.
"""
import sys
import time
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List

# Ensure UTF-8 output encoding on Windows console to prevent UnicodeEncodeError with emojis
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure") and sys.stdout is not None:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure") and sys.stderr is not None:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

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

    def _log(self, cycle_log: List[str], message: str):
        """Appends message to cycle_log and safely prints to console without encoding crashes."""
        cycle_log.append(message)
        try:
            print(message)
        except UnicodeEncodeError:
            try:
                safe_msg = message.encode(sys.stdout.encoding or "ascii", errors="replace").decode(sys.stdout.encoding or "ascii")
                print(safe_msg)
            except Exception:
                pass
        except Exception:
            pass

    def run_full_autonomous_cycle(self, risk_mode: str = "auto", auto_place_bets: bool = False) -> Dict[str, Any]:
        """
        Executes the Daily Quantitative Cycle:
        1. Scans Szerencsejáték.hu matches.
        2. Filters for terminal minKotes eligibility and mathematical +EV.
        3. Ranks matches multi-variably (Diamond, Gold, Silver, Bronze).
        4. Google Gemini Autonomous Agent evaluates & validates the top package.
        5. Places & cements the official Daily ranked tickets.
        6. Captures and persists execution telemetry diagnostics to SQLite & daily_slate_verified.json.
        """
        t_start = time.time()
        now_local = datetime.now()
        today_date_str = now_local.strftime("%Y-%m-%d")

        matches_scanned = 0
        matches_evaluated = 0
        plus_ev_count = 0
        status_code = "PENDING_RUN"
        status_message = ""
        cycle_log = []

        self._log(cycle_log, f"⏱️ [CIKLUS INDÍTVA] Időbélyeg: {now_local.strftime('%Y-%m-%d %H:%M:%S')}")

        all_blunders = []
        all_opportunities = []
        ranked_opportunities = []
        proven_opportunities = []
        bets_placed = []
        council_decision = {"approved_tickets": [], "strategy": "SYSTEM_3_4"}
        current_risk_mode = risk_mode

        try:
            # Stage 0: Automatikus elszámolás (befejezett, korábbi meccsek lezárása)
            try:
                from auditor.settlement import settlement_engine
                settled = settlement_engine.settle_pending_bets(force_all=True)
                if settled:
                    self._log(cycle_log, f"🏁 [AUTOMATIKUS ELSZÁMOLÁS] {len(settled)} db befejezett korábbi szelvény lezárva és a nyeremények jóváírva.")
            except Exception as e:
                self._log(cycle_log, f"⚠️ [ELSZÁMOLÁSI MEGJEGYZÉS] {e}")

            # Stage 1: Live Scraping from Szerencsejáték.hu
            matches = szerencsejatek_api.fetch_live_and_upcoming_matches() or []
            matches_scanned = len(matches)
            self._log(cycle_log, f"📡 [SZERENCSEJÁTÉK API] {matches_scanned} élő esemény sikeresen beolvasva.")

            # Stage 1.5: Kvótatakarékos Pinnacle szinkronizáció CSAK a kínálatban lévő ligákra
            active_leagues = list(set(m.get("league", "") for m in matches if m.get("league")))
            market_odds_collector.sync_the_odds_api(force=False, szrt_leagues=active_leagues)
            quota_left = market_odds_collector.cache.get("quota_remaining", "?")
            self._log(cycle_log, f"⚡ [PINNACLE CLV BENCHMARK] {len(market_odds_collector.cache.get('sports_odds', []))} meccs a benchmarkban ({len(active_leagues)} aktív liga). Kvóta: {quota_left} req.")

            bankroll_state = db.get_current_bankroll_summary()
            current_risk_mode = bankroll_manager.determine_effective_risk_mode(bankroll_state) if risk_mode == "auto" else risk_mode
            min_ev = config.MIN_EV_THRESHOLD_MAP.get(current_risk_mode, 0.035)

            # Quantitative Evaluation per match
            for match in matches:
                matches_evaluated += 1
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

            self._log(cycle_log, f"🔍 [KÖNYVVIZSGÁLAT] {len(all_blunders)} piaci anomália feltárva.")
            self._log(cycle_log, f"🎯 [ÉRTÉKKERESŐ] {len(all_opportunities)} terminál-kompatibilis +EV lehetőség azonosítva.")

            # Stage 2: Multi-Variable AI Ranking & Classification (Diamond / Gold / Silver)
            ranked_opportunities = rank_engine.rank_and_classify_opportunities(all_opportunities)
            diamonds = sum(1 for o in ranked_opportunities if o.get("rank_tier") == "DIAMOND")
            golds = sum(1 for o in ranked_opportunities if o.get("rank_tier") == "GOLD")
            self._log(cycle_log, f"💎 [AI RANGSOROLÁS] {diamonds} db Gyémánt, {golds} db Arany fokozatú meccs beazonosítva.")

            # Log active dynamic calibrations if any
            calibrated_opps = [o for o in ranked_opportunities if o.get("league_multiplier", 1.0) != 1.0]
            if calibrated_opps:
                cal_summary = ", ".join(f"{o.get('league')}: {o.get('league_multiplier')}x" for o in calibrated_opps[:3])
                self._log(cycle_log, f"📈 [ADAPTÍV LIGASÚLYOZÁS] Kalibrált ligák a kínálatban: {cal_summary}")

            # Stage 3: Google Gemini Autonomous Dealmaker Agent Validation
            proven_opportunities = [o for o in ranked_opportunities if o.get("rank_tier") in ("DIAMOND", "GOLD") and o.get("calibrated_ev", o.get("ev_percentage", 0)) >= 6.0]
            
            council_decision = {"approved_tickets": proven_opportunities, "strategy": "VALUE_PORTFOLIO"}
            if proven_opportunities:
                try:
                    council_decision = research_agent.evaluate_and_orchestrate_daily_tickets(proven_opportunities, bankroll_state)
                    appr_count = len(council_decision.get("approved_tickets", []))
                    c_status = council_decision.get("council_status", "VALIDATED")
                    self._log(cycle_log, f"👑 [DÖNTÉSHOZÓ KONSZÍLIUM ({c_status})] {appr_count} db meccs jóváhagyva a portfólióba.")
                    if council_decision.get("ai_learning_critique"):
                        self._log(cycle_log, f"🧠 [TUDÁSBÁZIS-SZŰRÉS] {council_decision['ai_learning_critique']}")
                    if council_decision.get("rejected_matches"):
                        for rej in council_decision["rejected_matches"]:
                            self._log(cycle_log, f"🛑 [VÉTÓ] Meccs {rej.get('match_id')}: {rej.get('veto_reason')}")
                except Exception as e:
                    self._log(cycle_log, f"⚠️ [AGENT FALLBACK] Helyi matematikai döntéshozó aktiválva: {e}")
            else:
                self._log(cycle_log, "🛡️ [TŐKEVÉDELEM] Ma nem találtunk valódi matematikai előnyű (+EV) meccset a piacon. 0 szelvény javasolt, a tőke a Széfben marad.")

            # Stage 4: Autonomous Profit-Taking & Vault Skimming
            fresh_state = db.get_current_bankroll_summary()
            skim_result = bankroll_manager.check_and_execute_autonomous_profit_skim(fresh_state, ranked_opportunities)
            if skim_result.get("skim_executed"):
                self._log(cycle_log, f"🏦 [BIZTONSÁGI SZÉF] {skim_result['reason']}")

            # Stage 5: Deduplication & Cementing (Strict 1:1 Identity with Daily Offer)
            existing_pending = db.get_pending_bets()
            today_pending = [b for b in existing_pending if (str(b.get("placed_at", "")).startswith(today_date_str) or str(b.get("schedule", "")).startswith(today_date_str))]
            approved_tickets = council_decision.get("approved_tickets", [])

            if matches_scanned == 0:
                status_code = "ERROR"
                status_message = "Hálózati vagy lekérdezési hiba: nem érkezett mérkőzés a Szerencsejáték Zrt. kínálatából."
            elif today_pending:
                self._log(cycle_log, f"🔒 [NAPI SZELVÉNY ZÁROLVA] A mai ({today_date_str}) {len(today_pending)} db hivatalos szelvény már rögzítve van az adatbázisban, napközben nincs új tétrakás.")
                plus_ev_count = len(today_pending)
                status_code = "SUCCESS_WITH_OFFERS"
                status_message = f"Sikeres elemzés: {plus_ev_count} db szigorú +EV értékfogadás játékban."
            elif approved_tickets:
                plus_ev_count = len(approved_tickets)
                status_code = "SUCCESS_WITH_OFFERS"
                status_message = f"Sikeres elemzés: {plus_ev_count} db szigorú +EV értékfogadás játékban."

                if auto_place_bets:
                    existing_match_ids = set(b["match_id"] for b in existing_pending)
                    for opp in approved_tickets:
                        if opp["match_id"] in existing_match_ids:
                            continue

                        f_state = db.get_current_bankroll_summary()
                        active_bankroll = f_state.get("active_bankroll_huf", 100000.0)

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

                    self._log(cycle_log, f"💰 [SZELVÉNY ZÁROLVA] {len(bets_placed)} db rangsorolt szelvény bejegyezve mára.")
            else:
                plus_ev_count = 0
                status_code = "CAPITAL_PROTECTION_NO_EV"
                status_message = "A mai napon lefutott az elemzés, de nincs szigorú +EV / Kelly feltételnek megfelelő mérkőzés. A tőke a Széfben marad."

        except Exception as e:
            status_code = "ERROR"
            status_message = f"Hiba az autonóm ciklus futtatása közben: {str(e)}"
            self._log(cycle_log, f"❌ [CIKLUS HIBA] {e}")

        # Compute execution time & build diagnostics object
        t_elapsed = round(time.time() - t_start, 3)
        diagnostics = {
            "run_date": today_date_str,
            "last_updated": now_local.strftime("%Y-%m-%d %H:%M"),
            "run_timestamp": now_local.strftime("%Y-%m-%d %H:%M:%S"),
            "matches_scanned": matches_scanned,
            "matches_evaluated": matches_evaluated,
            "plus_ev_count": plus_ev_count,
            "execution_time_seconds": t_elapsed,
            "status_code": status_code,
            "status_message": status_message,
            "cycle_log": cycle_log
        }

        # Persist telemetry to SQLite
        try:
            if hasattr(db, "record_engine_run_diagnostics"):
                db.record_engine_run_diagnostics(diagnostics)
        except Exception as db_err:
            self._log(cycle_log, f"⚠️ [DIAGNOSZTIKA PERZISZTENCIA HIBA] {db_err}")

        # Generate / Update daily_slate_verified.json locally
        try:
            bankroll_summary = db.get_current_bankroll_summary()
            slate_bets = []
            if status_code == "SUCCESS_WITH_OFFERS":
                all_p = db.get_pending_bets()
                slate_bets = [
                    b for b in all_p
                    if (str(b.get("placed_at", "")).startswith(today_date_str) or str(b.get("schedule", "")) >= today_date_str)
                ]
                if not slate_bets:
                    for opp in approved_tickets:
                        slate_bets.append({
                            "id": opp.get("match_id"),
                            "event_code": opp.get("event_code", str(opp.get("match_id", "")).replace("SZ_", "")),
                            "match_desc": opp.get("match_desc", ""),
                            "sport": opp.get("sport", "football"),
                            "league": opp.get("league", ""),
                            "schedule": opp.get("schedule", ""),
                            "bet_market": opp.get("bet_market", "1X2"),
                            "selection": opp.get("selection", "1"),
                            "odds_taken": opp.get("odds_taken", 1.5),
                            "model_probability": opp.get("model_probability", 0.5),
                            "ev_percentage": opp.get("ev_percentage", 5.0),
                            "stake_huf": 1500.0,
                            "potential_payout_huf": round(1500.0 * opp.get("odds_taken", 1.5)),
                            "status": "PENDING",
                            "rationale": opp.get("rationale", "Kvantitatív értékfogadás.")
                        })

            slate_payload = {
                "engine": "Alíz Autonomous Engine (Local)",
                "generated_at": now_local.strftime("%Y-%m-%d %H:%M:%S"),
                "date": today_date_str,
                "execution_time_seconds": t_elapsed,
                "matches_synced_count": matches_scanned,
                "matches_evaluated_count": matches_evaluated,
                "plus_ev_count": len(slate_bets) if status_code == "SUCCESS_WITH_OFFERS" else 0,
                "bankroll_status": {
                    "current_bankroll_huf": bankroll_summary.get("current_bankroll_huf", bankroll_summary.get("bankroll_huf", 100000.0)),
                    "free_capital_huf": bankroll_summary.get("free_capital_huf", 100000.0),
                    "vault_profit_huf": bankroll_summary.get("vault_profit_huf", 0.0)
                },
                "cycle_status": status_code,
                "status_code": status_code,
                "status_message": status_message,
                "pending_bets_count": len(slate_bets),
                "pending_bets": slate_bets
            }
            slate_path = Path(__file__).resolve().parent / "daily_slate_verified.json"
            with open(slate_path, "w", encoding="utf-8") as f:
                json.dump(slate_payload, f, ensure_ascii=False, indent=2)
        except Exception as slate_err:
            self._log(cycle_log, f"⚠️ [SLATE GENERÁLÁSI HIBA] {slate_err}")

        audit = performance_auditor.compute_full_audit()
        self._log(cycle_log, f"📊 [EGYENLEG] Összes vagyon: {audit['total_net_worth_huf']:,.0f} Ft (🔒 Széf: {audit['vault_profit_huf']:,.0f} Ft | 🟢 Aktív: {audit['current_bankroll_huf']:,.0f} Ft) | ROI: {audit['roi_percentage']:+.2f}%")

        return {
            "cycle_log": cycle_log,
            "risk_mode": current_risk_mode,
            "bets_placed": bets_placed,
            "top_opportunities": ranked_opportunities[:6] if ranked_opportunities else [],
            "strategy": council_decision.get("strategy", "SYSTEM_3_4"),
            "audit_summary": audit,
            "diagnostics": diagnostics
        }

orchestrator = AgentOrchestrator()
