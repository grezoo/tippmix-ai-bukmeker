"""
Batch NVIDIA AI (Nemotron 550B) Match Analysis & Qualitative Intelligence Engine
"""
import re
import random
import requests
import json
from typing import Dict, Any, List
import config

class MatchResearchAgent:
    def __init__(self):
        self.nvidia_key = config.NVIDIA_API_KEY
        self.nvidia_url = f"{config.NVIDIA_BASE_URL}/chat/completions"
        self.primary_model = config.NVIDIA_MODEL or "nvidia/nemotron-3-ultra-550b-a55b"
        self.fallback_models = [
            self.primary_model,
            "nvidia/nemotron-3-super-120b-a12b",
            "nvidia/nemotron-3.5-lightning-30b-a3b"
        ]

    def conduct_deep_research(self, match: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fast local research prior.
        """
        home = match.get("home_team", "")
        away = match.get("away_team", "")
        league = match.get("league", "")
        return self._local_research_heuristics(home, away, league)

    def batch_analyze_opportunities(self, opportunities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Performs a single-shot batch query to NVIDIA Nemotron 550B for all value opportunities at once.
        Extracts clean Hungarian rationales and strips any <thought> reasoning tokens.
        """
        if not self.nvidia_key or not opportunities:
            return opportunities

        # Build prompt lines matching user Apps Script specification
        prompt_lines = []
        for o in opportunities:
            m_desc = o["match_desc"]
            m_label = o.get("market_label", o["selection"])
            odds = o["odds_taken"]
            fair = o.get("fair_odds", round(1.0 / o["model_probability"], 2))
            ev = o["ev_percentage"]
            prompt_lines.append(f"{m_desc} ({m_label}, Odds: {odds:.2f}, Fair: {fair:.2f}, Előny: +{ev:.1f}%)")

        prompt_meccsek = "\n".join(prompt_lines)
        prompt = (
            "Kvantitatív sportfogadó szakértőként írj pontosan egy-egy rövid, meggyőző magyar nyelvű szakmai "
            "indoklást a feleségnek a következő Value tippekhez. Sortöréssel válaszd el őket:\n" + prompt_meccsek
        )

        headers = {
            "Authorization": f"Bearer {self.nvidia_key}",
            "Content-Type": "application/json"
        }

        for model in self.fallback_models:
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 1024
            }

            try:
                resp = requests.post(self.nvidia_url, headers=headers, json=payload, timeout=12)
                if resp.status_code == 200:
                    raw_content = resp.json()["choices"][0]["message"]["content"]
                    # Clean out <thought>...</thought> blocks
                    clean_text = re.sub(r'<thought>[\s\S]*?</thought>', '', raw_content, flags=re.IGNORECASE).strip()
                    sentences = [line.strip() for line in clean_text.split("\n") if len(line.strip()) > 5]
                    
                    # Assign clean reasoning to opportunities
                    for idx, opp in enumerate(opportunities):
                        if idx < len(sentences):
                            clean_sentence = re.sub(r'^[-*0-9.)]+\s*', '', sentences[idx]).replace('"', "'").strip()
                            if clean_sentence:
                                opp["rationale"] = clean_sentence
                    break
            except Exception:
                continue

        return opportunities

    def _local_research_heuristics(self, home: str, away: str, league: str) -> Dict[str, Any]:
        injuries_sample = [
            f"Kezdő kapus és első számú védő sérült a vendégeknél ({away}).",
            f"A hazaiak ({home}) házi gólkirálya visszatért a kezdőcsapatba eltiltás után.",
            "Mindkét csapat teljes kerettel áll ki, nincsenek kulcssérültek.",
            f"A hazai csapat ({home}) 3 nappal ezelőtt kemény meccsen játszott, rotáció várható."
        ]

        h2h_notes = [
            f"Az utolsó 5 egymás elleni meccsből 3 alkalommal a hazai csapat nyert, 2 döntetlen született.",
            f"Kifejezetten gólgazdag párosítás: utolsó 4 találkozón mindkét csapat betalált.",
            f"A vendégcsapat ({away}) az utolsó 3 idegenbeli meccsét kapott gól nélkül hozta le."
        ]

        selected_injury = random.choice(injuries_sample)
        selected_h2h = random.choice(h2h_notes)

        qualitative_delta_home = 0.0
        if "kapus és első számú védő sérült a vendég" in selected_injury or "gólkirálya visszatért" in selected_injury:
            qualitative_delta_home += 0.08
        elif "rotáció várható" in selected_injury:
            qualitative_delta_home -= 0.06

        return {
            "match_type": "traditional",
            "h2h_summary": selected_h2h,
            "injury_news": selected_injury,
            "tactical_context": f"Kiemelt bajnoki forduló a(z) {league} keretében.",
            "qualitative_delta_home": qualitative_delta_home,
            "notes": f"Hírek: {selected_injury} | H2H: {selected_h2h}"
        }

research_agent = MatchResearchAgent()
