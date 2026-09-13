"""
News, Squad & Injury Intelligence Factor Model
Synthesizes verified injury reports, key absences (e.g. Starting Goalkeeper, Top Goalscorer)
and derives quantitative offensive/defensive xG adjustments (lambda/mu shifts).
"""
from typing import Dict, Any, List, Optional

class NewsSquadFactorModel:
    def __init__(self):
        # Empirical positional impact weights on expected goals
        self.goalkeeper_impact = 0.28    # Opponent xG increase if primary GK is out
        self.striker_impact = 0.32       # Team xG decrease if primary goalscorer is out
        self.cb_anchor_impact = 0.20     # Opponent xG increase if defensive leader is out
        self.playmaker_impact = 0.18     # Team xG decrease if primary creator is out

    def evaluate_squad_impact(
        self,
        home_team: str,
        away_team: str,
        intel_report: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Evaluates squad delta between home and away teams.
        Returns lambda modifiers for Home and Away.
        """
        if not intel_report or intel_report.get("status") in ["NO_DATA", "EMPTY"]:
            return {
                "factor_name": "NEWS_SQUAD_IMPACT",
                "is_active": False,
                "delta_home_attack": 0.0,
                "delta_home_defense": 0.0,
                "delta_away_attack": 0.0,
                "delta_away_defense": 0.0,
                "net_home_advantage_shift": 0.0,
                "notes": "Nincs igazolt kulcssérülés vagy extrém csapathír."
            }

        injuries = intel_report.get("injuries", [])
        home_att_mod = 0.0
        home_def_mod = 0.0
        away_att_mod = 0.0
        away_def_mod = 0.0
        findings = []

        for inj in injuries:
            team = inj.get("team", "").lower()
            role = inj.get("role", "").lower()
            player = inj.get("player_name", "Kulcsjátékos")
            is_confirmed_out = inj.get("status") in ["OUT", "SUSPENDED", "SÉRÜLT", "ELTILTVA"]

            if not is_confirmed_out:
                continue

            if team in home_team.lower():
                if "goalkeeper" in role or "kapus" in role:
                    home_def_mod += self.goalkeeper_impact
                    findings.append(f"Hazai kezdőkapus hiányzik ({player}): +{self.goalkeeper_impact:.2f} kapott xG")
                elif "striker" in role or "forward" in role or "csatár" in role:
                    home_att_mod -= self.striker_impact
                    findings.append(f"Hazai gólkirály hiányzik ({player}): -{self.striker_impact:.2f} lőtt xG")
                elif "defender" in role or "védő" in role:
                    home_def_mod += self.cb_anchor_impact
                    findings.append(f"Hazai kulcsvédő hiányzik ({player}): +{self.cb_anchor_impact:.2f} kapott xG")
                elif "midfield" in role or "középpályás" in role:
                    home_att_mod -= self.playmaker_impact
                    findings.append(f"Hazai karmester hiányzik ({player}): -{self.playmaker_impact:.2f} lőtt xG")

            elif team in away_team.lower():
                if "goalkeeper" in role or "kapus" in role:
                    away_def_mod += self.goalkeeper_impact
                    findings.append(f"Vendég kezdőkapus hiányzik ({player}): +{self.goalkeeper_impact:.2f} kapott xG")
                elif "striker" in role or "forward" in role or "csatár" in role:
                    away_att_mod -= self.striker_impact
                    findings.append(f"Vendég gólkirály hiányzik ({player}): -{self.striker_impact:.2f} lőtt xG")
                elif "defender" in role or "védő" in role:
                    away_def_mod += self.cb_anchor_impact
                    findings.append(f"Vendég kulcsvédő hiányzik ({player}): +{self.cb_anchor_impact:.2f} kapott xG")
                elif "midfield" in role or "középpályás" in role:
                    away_att_mod -= self.playmaker_impact
                    findings.append(f"Vendég karmester hiányzik ({player}): -{self.playmaker_impact:.2f} lőtt xG")

        # Net impact on lambda_home and mu_away:
        # lambda_home is influenced by (home attack + away defensive weakness)
        # mu_away is influenced by (away attack + home defensive weakness)
        delta_lambda_home = round(home_att_mod + away_def_mod, 3)
        delta_mu_away = round(away_att_mod + home_def_mod, 3)

        is_active = abs(delta_lambda_home) > 0.05 or abs(delta_mu_away) > 0.05
        notes = " | ".join(findings) if findings else "Sérülésjelentés feldolgozva: elhanyagolható hatás a kezdőcsapatokra."

        return {
            "factor_name": "NEWS_SQUAD_IMPACT",
            "is_active": is_active,
            "delta_lambda_home": delta_lambda_home,
            "delta_mu_away": delta_mu_away,
            "findings_count": len(findings),
            "notes": notes
        }

news_squad_factor = NewsSquadFactorModel()
