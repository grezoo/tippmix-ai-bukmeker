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
        min_ev_threshold: float = 0.025
    ) -> List[Dict[str, Any]]:
        """
        Scans all available betting markets for mathematical edge (+EV).
        The agent has complete autonomy to bet on 1X2, Over/Under, BTTS, Even/Odd,
        underdogs, draws, or favorites, as long as positive Expected Value is proven.
        """
        opportunities = []
        match_id = match["id"]
        home = match["home_team"]
        away = match["away_team"]
        league = match["league"]
        sport = match.get("sport", "football")

        for m_type, sz_odds_dict in sz_markets.items():
            fair_m = fair_probabilities.get(m_type)
            if not fair_m:
                continue

            for sel, sz_odds in sz_odds_dict.items():
                p_model = fair_m.get(sel)
                if not p_model or p_model <= 0 or sz_odds <= 1.0:
                    continue

                # Expected Value formula: EV = (p * Odds) - 1
                ev = (p_model * sz_odds) - 1.0

                if ev >= min_ev_threshold:
                    # Determine market human-readable description
                    market_label = self._format_market_label(m_type, sel, home, away)

                    # Detailed mathematical justification
                    fair_odds_val = 1.0 / p_model
                    edge_percent = round(ev * 100.0, 2)
                    math_reasoning = (
                        f"Kvantitatív Érték Fogadás (+EV): Saját becsült nyerési esély = {p_model*100:.1f}% "
                        f"(Tiszta Fair Odds: {fair_odds_val:.2f}) vs. Szerencsejáték kínált odds = {sz_odds:.2f}. "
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
                        "ev_percentage": edge_percent,
                        "math_reasoning": math_reasoning,
                        "rationale": rationale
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
