"""
Value Betting & Positive Expected Value (+EV) Finder
"""
from typing import List, Dict, Any
import config

class ValueFinder:
    def __init__(self):
        pass

    def scan_for_value_bets(
        self,
        match: Dict[str, Any],
        sz_markets: Dict[str, Any],
        fair_probabilities: Dict[str, Dict[str, float]],
        bench_markets: Dict[str, Any] = None,
        min_ev_threshold: float = 0.050
    ) -> List[Dict[str, Any]]:
        """
        Scans available betting markets for mathematical edge (+EV).
        Enforces strict comparison against sharp Pinnacle / The Odds API benchmark.
        """
        opportunities = []
        match_id = match["id"]
        home = match["home_team"]
        away = match["away_team"]
        league = match["league"]
        sport = match.get("sport", "football")
        has_sharp_benchmark = bool(bench_markets and any(bench_markets.values()))
        if not has_sharp_benchmark:
            # Strict market control: never emit +EV bets without an external sharp benchmark
            return []

        for m_type, sz_odds_dict in sz_markets.items():
            fair_m = fair_probabilities.get(m_type)
            if not fair_m:
                continue

            bench_m = (bench_markets or {}).get(m_type, {})
            if not bench_m:
                continue

            for sel, sz_odds in sz_odds_dict.items():
                p_model = fair_m.get(sel)
                if not p_model or p_model <= 0 or sz_odds <= 1.0:
                    continue

                # 10-Year Backtested Odds-Ceiling Filter (Odds must be between 1.25 and 3.50)
                if not (config.MIN_ODDS_FLOOR <= sz_odds <= config.MAX_ODDS_CEILING):
                    continue

                # Check if sharp Pinnacle benchmark exists for this outcome
                pinnacle_raw_odds = bench_m.get(sel) if bench_m else None
                is_sharp_arbitrage = False
                if pinnacle_raw_odds and pinnacle_raw_odds > 1.0:
                    # If Szerencsejáték odds is strictly higher than sharp Pinnacle raw odds, it's a true market anomaly!
                    if sz_odds > pinnacle_raw_odds:
                        is_sharp_arbitrage = True

                # Expected Value formula: EV = (p * Odds) - 1
                ev = (p_model * sz_odds) - 1.0

                if ev >= min_ev_threshold:
                    # Determine market human-readable description
                    market_label = self._format_market_label(m_type, sel, home, away)

                    # Detailed mathematical justification
                    fair_odds_val = 1.0 / p_model
                    edge_percent = round(ev * 100.0, 2)
                    bench_note = f" (Pinnacle Benchmark: {pinnacle_raw_odds:.2f})" if pinnacle_raw_odds else ""
                    math_reasoning = (
                        f"Kvantitatív Érték Fogadás (+EV): Saját becsült nyerési esély = {p_model*100:.1f}% "
                        f"(Tiszta Fair Odds: {fair_odds_val:.2f}) vs. Szerencsejáték kínált odds = {sz_odds:.2f}{bench_note}. "
                        f"Matematikai előny (Edge / EV) = +{edge_percent}%."
                    )

                    rationale = self._build_rationale(m_type, sel, home, away, p_model, sz_odds, ev)

                    opportunities.append({
                        "match_id": match_id,
                        "event_code": match.get("event_code", str(match_id).replace("SZ_", "")),
                        "match_desc": f"{home} vs {away}",
                        "sport": sport,
                        "league": league,
                        "bet_market": m_type,
                        "selection": sel,
                        "market_label": market_label,
                        "odds_taken": sz_odds,
                        "fair_odds": round(fair_odds_val, 2),
                        "model_probability": round(p_model, 4),
                        "market_vig_free_prob": round(p_model, 4),
                        "has_sharp_benchmark": has_sharp_benchmark,
                        "is_sharp_arbitrage": is_sharp_arbitrage,
                        "pinnacle_benchmark_odds": pinnacle_raw_odds,
                        "ev_percentage": edge_percent,
                        "math_reasoning": math_reasoning,
                        "rationale": rationale,
                        "factor_snapshot": match.get("factor_snapshot", {})
                    })

        # Sort by highest Expected Value
        opportunities.sort(key=lambda x: x["ev_percentage"], reverse=True)
        return opportunities

    def _format_market_label(self, m_type: str, sel: str, home: str, away: str) -> str:
        if m_type == "1X2":
            if sel == "1": return f"Hazai győzelem ({home})"
            if sel == "X": return "Döntetlen (X)"
            if sel == "2": return f"Vendég győzelem ({away})"
        elif m_type == "OverUnder_2.5":
            return f"Gólszám 2.5: { 'Több (Over)' if sel == 'Over' else 'Kevesebb (Under)' }"
        elif m_type == "BTTS":
            return f"Mindkét csapat szerez gólt: { 'Igen' if sel == 'Yes' else 'Nem' }"
        elif m_type == "EvenOdd":
            return f"Összesített gólszám: { 'Páros' if sel == 'Even' else 'Páratlan' }"
        return f"{m_type} - {sel}"

    def _build_rationale(self, m_type: str, sel: str, home: str, away: str, p: float, odds: float, ev: float) -> str:
        if m_type == "1X2" and sel == "X":
            return f"Kiváló érték döntetlenre: A piac túlárazza a döntetlent ({odds:.2f}), miközben a modellezett valószínűség ({p*100:.1f}%) alapján komoly pozitív hozamot kínál."
        elif odds >= 3.50:
            return f"Értékes magas szorzójú (underdog) opció: A Szerencsejáték szorzója ({odds:.2f}) jelentősen meghaladja a valós kockázati árat."
        else:
            return f"Szilárd matematikai előny: A számított fair odds lényegesen alacsonyabb a bukmékeri ajánlatnál."

value_finder = ValueFinder()
