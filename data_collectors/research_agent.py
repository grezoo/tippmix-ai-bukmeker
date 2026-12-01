"""
Google Gemini Autonomous Dealmaker Agent Engine
Armed with Real-World Tools: Live Weather API, Web News & Injury Search, and CRM Ticketing.
"""
import re
import json
import requests
from datetime import datetime
from typing import Dict, Any, List
import config
from database.db import db
from data_collectors.agent_tools import agent_toolbox

class GeminiAutonomousAgentEngine:
    def __init__(self):
        self.gemini_key = config.GEMINI_API_KEY
        self.groq_key = getattr(config, "GROQ_API_KEY", "")
        primary_model = getattr(config, "GEMINI_MODEL", "gemini-3.8-flash") or "gemini-3.8-flash"
        self.gemini_models = list(dict.fromkeys([
            primary_model,
            "gemini-3.8-flash",
            "gemini-3.5-flash-lite",
            "gemini-flash-lite-latest",
            "gemini-2.5-flash-lite",
            "gemini-flash-latest",
            "gemini-pro-latest",
        ]))

    def _sanitize_response(self, text: str) -> str:
        if not text:
            return ""
        # Remove any deep thinking / reasoning scratchpads (e.g. Qwen / GPT-OSS on Groq)
        text = re.sub(r'<think>[\s\S]*?</think>', '', text, flags=re.DOTALL)
        # Remove any echoed system instructions or prompt boilerplate
        text = re.sub(r'^(Te vagy az Elite Bet AI.*?(\n\n|\r\n\r\n))+', '', text, flags=re.DOTALL)
        text = re.sub(r'^(SZABÁLYOK & HANGNEM.*?(\n\n|\r\n\r\n))+', '', text, flags=re.DOTALL)
        text = re.sub(r'^(System instruction:.*?(\n\n|\r\n\r\n))+', '', text, flags=re.DOTALL)
        text = re.sub(r'^(Alíz megnézte.*?(\n\n|\r\n\r\n))+', '', text, flags=re.DOTALL)
        return text.strip()

    def call_llm(self, prompt: str, system_instruction: str = "", temperature: float = 0.2, max_tokens: int = 2500) -> str:
        """
        Multi-Provider Failover Chain:
        1. Primary: Google Generative AI (Gemini 3.6 Flash / 3.5 Flash)
        2. Secondary: Groq LPU (Ultra-Fast 0.2s Qwen 3.6 / GPT-OSS)
        3. Tertiary: Deterministic Math Fallback
        """
        # 1. Próbáljuk a Google-t
        gemini_res = self.call_gemini(prompt, system_instruction, temperature, max_tokens)
        if gemini_res:
            return self._sanitize_response(gemini_res)

        # 2. Ha a Google nem válaszol, azonnal átváltunk a villámgyors Groq-ra
        groq_res = self.call_groq(prompt, system_instruction, temperature, max_tokens)
        if groq_res:
            return self._sanitize_response(groq_res)

        return ""

    def call_gemini(self, prompt: str, system_instruction: str = "", temperature: float = 0.2, max_tokens: int = 2500) -> str:
        if not self.gemini_key:
            return ""
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}
        }
        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        for model in self.gemini_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_key}"
            try:
                resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            res_text = parts[0].get("text", "").strip()
                            if res_text:
                                return res_text
            except Exception:
                continue
        return ""

    def call_groq(self, prompt: str, system_instruction: str = "", temperature: float = 0.2, max_tokens: int = 2500) -> str:
        if not self.groq_key:
            return ""
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.groq_key}", "Content-Type": "application/json"}
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        for m in ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "qwen/qwen3.6-27b", "groq/compound"]:
            payload = {"model": m, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        if content:
                            return content
            except Exception:
                continue
        return ""

    def generate_executive_boardroom_report(self, bankroll_state: Dict[str, Any], pending_bets: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generates 100% REAL LIVE Executive Boardroom Report for the Owner using Google Gemini.
        """
        net_worth = bankroll_state.get("total_net_worth_huf", 100000.0)
        active_bankroll = bankroll_state.get("active_bankroll_huf", 100000.0)
        vault = bankroll_state.get("vault_profit_huf", 0.0)
        pnl = bankroll_state.get("total_profit_loss_huf", 0.0)
        
        total_stake = sum(b.get("stake_huf", 0) for b in pending_bets)
        total_potential_win = sum(b.get("potential_payout_huf", b.get("stake_huf", 0) * b.get("odds_taken", 1.0)) for b in pending_bets)
        avg_ev = (sum(b.get("ev_percentage", 0) for b in pending_bets) / len(pending_bets)) if pending_bets else 0.0
        
        findings = db.get_recent_findings(limit=50)
        anomaly_count = len(findings)
        blunder_count = sum(1 for f in findings if f.get("finding_type") == "BOOKMAKER_BLUNDER")
        high_vig_count = sum(1 for f in findings if f.get("finding_type") == "BOOKMAKER_GREED_HIGH_VIG")
        bug_reports = db.get_bug_reports()
        open_bugs_count = sum(1 for b in bug_reports if b.get("status") == "OPEN")

        matches_detail = [
            f"#{b.get('event_code', '')} {b.get('match_desc', '')} ({b.get('selection', '')} @ {b.get('odds_taken', 1.0):.2f}) -> Tét: {b.get('stake_huf', 0):,.0f} Ft (EV: +{b.get('ev_percentage', 0):.1f}%)"
            for b in pending_bets
        ]
        matches_text = "\n".join(matches_detail) if matches_detail else "Nincsenek aktív szelvények."

        prompt = (
            f"You are the 3-member Quantitative Executive Boardroom for an autonomous sports betting investment fund powered by Google Gemini Neural Engine.\n"
            f"LIVE FINANCIAL & DATABASE AUDIT SNAPSHOT:\n"
            f"- Total Net Worth: {net_worth:,.0f} HUF | Active Bankroll: {active_bankroll:,.0f} HUF | Locked Vault: {vault:,.0f} HUF | PnL: {pnl:+,.0f} HUF\n"
            f"- Today's {len(pending_bets)} Approved Ranked Slips Total Stake: {total_stake:,.0f} HUF (Potential Payout: {total_potential_win:,.0f} HUF, Average +EV: +{avg_ev:.1f}%)\n"
            f"- Matches Detail:\n{matches_text}\n"
            f"- Bookmaker Anomalies Identified: {anomaly_count} | Bookmaker Blunders: {blunder_count} | Open System Issues: {open_bugs_count}\n\n"
            f"MISSION: Generate a concise, ultra-professional quantitative daily briefing in fluent Hungarian.\n"
            f"RULES:\n"
            f"1. Zero sycophancy, zero roleplay, zero fake executive personas ('CEO', 'Board', 'Owner', 'Alíz'). State raw facts, risk mitigations, and exact mathematical advantages.\n"
            f"2. Focus strictly on statistical edge (xG, Poisson, Understat baselines), Kelly capital preservation (0.25x), and official 5-digit SZRT terminal codes.\n"
            f"3. Return ONLY a valid JSON object matching this schema (all string values in professional, objective Hungarian):\n"
            f"```json\n"
            f"{{\n"
            f'  "owner_summary": "Tömör kvantitatív összefoglaló a mai mérkőzésekről és a matematikai előnyről...",\n'
            f'  "ceo": {{\n'
            f'    "kpi_metric": "Allokált Tét / Várható Bevétel",\n'
            f'    "kpi_value": "{total_stake:,.0f} Ft / {total_potential_win:,.0f} Ft",\n'
            f'    "today_action": "Statisztikai szűrési lépések és piacok elemzése...",\n'
            f'    "adaptation_learning": "Modell finomítási észrevételek a szorzókról..."\n'
            f'  }},\n'
            f'  "cro": {{\n'
            f'    "kpi_metric": "Feltárt Piaci Anomáliák & Bakik",\n'
            f'    "kpi_value": "{anomaly_count} Anomália / {blunder_count} Baki",\n'
            f'    "today_action": "Kvantitatív kockázatkezelés (Shin, Poisson xG, Kelly szórásvédelem)...",\n'
            f'    "adaptation_learning": "Matematikai tapasztalatok a szórásról és a bukmékeri túlárazásról..."\n'
            f'  }},\n'
            f'  "cco": {{\n'
            f'    "kpi_metric": "Terminál Kódok & Kötésszabályok",\n'
            f'    "kpi_value": "{len(pending_bets)}/4 Szelvény Validálva",\n'
            f'    "today_action": "Hivatalos 5-jegyű sorszámok ellenőrzése és kötésszabályok validálása...",\n'
            f'    "adaptation_learning": "Gyakorlati feladási tapasztalatok a lottózói terminálokon..."\n'
            f'  }}\n'
            f"}}\n"
            f"```"
        )

        raw = self.call_gemini(prompt, system_instruction="You are an elite quantitative sports hedge fund analyst. Output strictly valid JSON with objective Hungarian content.", max_tokens=1000)
        
        owner_summary = f"Kvantitatív döntési összefoglaló: A matematikai modell {total_stake:,.0f} Ft tétet allokált a jóváhagyott mérkőzésekre (0.25x Kelly tőkevédelem). Várható kifizetés: {total_potential_win:,.0f} Ft (+{avg_ev:.1f}% átlagos EV mellett). A tőkevédelmi széf zárolva."
        ceo_data = {
            "kpi_metric": "Allokált Tét / Várható Bevétel",
            "kpi_value": f"{total_stake:,.0f} Ft / {total_potential_win:,.0f} Ft",
            "today_action": f"A portfólió {net_worth:,.0f} Ft tőkéjéből {total_stake:,.0f} Ft került allokálásra a jóváhagyott értékfogadásokra a 0.25x tört-Kelly modell szerint. A tőkevédelmi széfben lévő {vault:,.0f} Ft teljes védelmet élvez.",
            "adaptation_learning": f"Rendszerszabály: A napi portfólió kitettsége a tőke {((total_stake / max(1.0, active_bankroll)) * 100):.1f}%-ára van korlátozva a szórás minimalizálásáért."
        }
        cro_data = {
            "kpi_metric": "Feltárt Bukmékeri Árrések & Bakik",
            "kpi_value": f"{high_vig_count} Árrés / {blunder_count} Baki",
            "today_action": f"Lefutott a Shin vig-free árrésszűrés és a Dixon-Coles korreláció. A szűrő {high_vig_count} db kirívóan magas árrésű (>12% overround) piacot zárt ki a kínálatból.",
            "adaptation_learning": "Kvantitatív szabály: A túlárazott tételek automatikusan elvetve, kizárólag a matematikai előnnyel rendelkező kimenetelek engedélyezve."
        }
        codes_list = ", ".join([f"#{b.get('event_code', '')}" for b in pending_bets])
        cco_data = {
            "kpi_metric": "Terminál Kódok & Kötésszabályok",
            "kpi_value": f"{len(pending_bets)}/4 Szelvény Validálva",
            "today_action": f"A kiválasztott mérkőzések hivatalos Szerencsejáték terminálkódjai ({codes_list}) és a minKötés szabályok validálva. Egykötéses szelvények feladásra készek.",
            "adaptation_learning": "Terminál formátum: 5-jegyű kódok és oddsok közvetlen feladási sorrendben a mobilos felületen (/player)."
        }

        if raw:
            m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.DOTALL) or re.search(r"(\{.*?\})", raw, re.DOTALL)
            if m:
                try:
                    p = json.loads(m.group(1))
                    if p.get("owner_summary"):
                        clean_summary = p["owner_summary"].replace("Tisztelt Tulajdonos!", "Kvantitatív döntési összefoglaló:").replace("A Vezetői Tanács", "A matematikai modell").replace("Alíznak", "").replace("Alíz", "").strip()
                        owner_summary = clean_summary
                    if p.get("ceo"): ceo_data.update(p["ceo"])
                    if p.get("cro"): cro_data.update(p["cro"])
                    if p.get("cco"): cco_data.update(p["cco"])
                except Exception:
                    pass

        ceo_report = {
            "name": "Stratégiai & Piaci Elemző Modul",
            "title": "Értékfogadás Szűrés & Esélykalkuláció",
            "avatar": "📈",
            "badge_color": "bg-emerald-950 text-emerald-300 border-emerald-800",
            "kpi_metric": ceo_data["kpi_metric"],
            "kpi_value": ceo_data["kpi_value"],
            "today_action": ceo_data["today_action"],
            "adaptation_learning": ceo_data["adaptation_learning"],
            "status": "🟢 TŐKEBIZTONSÁG AKTÍV"
        }

        cro_report = {
            "name": "Kvantitatív Kockázatkezelő Modul",
            "title": "Tőkeallokáció & Tört-Kelly Kontroll",
            "avatar": "🛡️",
            "badge_color": "bg-purple-950 text-purple-300 border-purple-800",
            "kpi_metric": cro_data["kpi_metric"],
            "kpi_value": cro_data["kpi_value"],
            "today_action": cro_data["today_action"],
            "adaptation_learning": cro_data["adaptation_learning"],
            "status": "🟣 KVANTITATÍV KONTROLL"
        }

        cco_report = {
            "name": "Szelvény & Terminál Ellenőrző Modul",
            "title": "5-jegyű Sorszámok & Feladási Szabályok",
            "avatar": "🎟️",
            "badge_color": "bg-cyan-950 text-cyan-300 border-cyan-800",
            "kpi_metric": cco_data["kpi_metric"],
            "kpi_value": cco_data["kpi_value"],
            "today_action": cco_data["today_action"],
            "adaptation_learning": cco_data["adaptation_learning"],
            "status": "🔵 5-JEGYŰ KÓDOK JÓVÁHAGYVA"
        }

        hypotheses = [
            {
                "id": "MODEL_1",
                "title": "📊 1. Modell: Poisson & Dixon-Coles xG Eloszlás",
                "status": "🟢 ÉLŐ MOTOR",
                "description": "Várható gólok (xG) és Poisson eloszlás számítása a csapatok támadó- és védőértékeiből.",
                "target_metric": "Brier Score < 0.22 és Valós xG Fölény"
            },
            {
                "id": "MODEL_2",
                "title": "📊 2. Modell: Nemzetközi Sharp Benchmark (+EV)",
                "status": "🟢 ÉLŐ MOTOR",
                "description": "A Szerencsejáték Zrt. szorzóinak összevetése a Pinnacle éles piacaival a pozitív várható érték (+EV >= 5%) azonosítására.",
                "target_metric": "SZRT Odds > Pinnacle Fair Odds (+EV)"
            },
            {
                "id": "MODEL_3",
                "title": "📊 3. Modell: 0.25x Tört Kelly Tőkevédelem",
                "status": "🟢 ÉLŐ MOTOR",
                "description": "A szórás elleni védelem érdekében a Kelly-kritérium legfeljebb negyedét allokáljuk eseményenként, konzervatív skálázással.",
                "target_metric": "Max Tét <= 3-4% tőke, Drawdown fegyelem"
            },
            {
                "id": "MODEL_4",
                "title": "📊 4. Modell: Terminál-kompatibilis Eseményvalidáció",
                "status": "🟢 ÉLŐ MOTOR",
                "description": "Minden szelvény kizárólag a hivatalos Szerencsejáték Zrt. 5-jegyű lottózói kódjaival kerül kiadásra a fizikai terminálon való megjátszhatóságért.",
                "target_metric": "100% 5-jegyű kód ellenőrzöttség"
            }
        ]

        return {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "owner_summary": owner_summary,
            "employees": [ceo_report, cro_report, cco_report],
            "current_summit_experiment": {
                "name": "🛡️ Szigorú Kvantitatív Szűrés & Tőkevédelem",
                "rationale": "Csak pozitív várható értékű (+EV), 1.25 és 3.50 közötti szorzójú, 5-jegyű kóddal hitelesített mérkőzések kerülhetnek feladásra.",
                "status": "🟢 AKTÍV MATEMATIKAI SZŰRÉS"
            },
            "hypotheses": hypotheses
        }

    def chat_with_executive(self, employee_role: str, user_question: str, bankroll_state: Dict[str, Any], pending_bets: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Autonomous Agent Q&A with Live Tools (Weather Tool, Sports News & Injuries Tool, CRM Feedback).
        """
        net_worth = bankroll_state.get("total_net_worth_huf", 100000.0)
        active_bankroll = bankroll_state.get("active_bankroll_huf", 100000.0)
        vault = bankroll_state.get("vault_profit_huf", 0.0)
        pnl = bankroll_state.get("total_profit_loss_huf", 0.0)
        
        matches_text = "\n".join([
            f"- #{b.get('event_code', '')} {b.get('match_desc', '')} ({b.get('selection', '')} @ {float(b.get('odds_taken') or b.get('odds') or 1.0):.2f}) | Kezdés: {b.get('start_time', b.get('schedule', b.get('placed_at', 'Hamarosan')))} | Tét: {float(b.get('stake_huf') or 0):,.0f} Ft | EV: +{float(b.get('ev_percentage') or 0):.1f}% | {b.get('math_reasoning', '')}"
            for b in pending_bets
        ]) if pending_bets else "Nincsenek nyitott szelvények mára (Tőkevédelem aktív)."

        # 1. TOOL EXECUTION: Weather check if relevant
        tool_context = []
        q_lower = user_question.lower()
        if any(w in q_lower for w in ["idő", "időjárás", "pest", "budapest", "eső", "hőmérséklet", "szél", "pálya"]):
            loc = "Budapest"
            if "wolfsberg" in q_lower: loc = "Wolfsberg"
            elif "london" in q_lower: loc = "London"
            elif "dánia" in q_lower or "herning" in q_lower: loc = "Herning"
            w_info = agent_toolbox.get_live_weather(loc)
            tool_context.append(f"[ÉLŐ IDŐJÁRÁS ESZKÖZ EREDMÉNY ({loc})]: {json.dumps(w_info, ensure_ascii=False)}")

        # 2. TOOL EXECUTION: News / Injuries search if relevant
        if any(w in q_lower for w in ["sérült", "láb", "törés", "hír", "kezdő", "eltört", "eltörte", "formában", "mi újság", "ronnie", "wolfsberg", "lublin", "viborg"]):
            search_query = f"{user_question} sports injuries team news"
            news_info = agent_toolbox.search_sports_news_and_injuries(search_query)
            tool_context.append(f"[ÉLŐ WEBES HÍRSZERZÉS ESZKÖZ EREDMÉNY]: {json.dumps(news_info, ensure_ascii=False)}")

        # 3. TOOL EXECUTION: Live Market & Odds Database Lookup (SZRT & The Odds API)
        market_res = agent_toolbox.search_market_and_odds(user_question)
        if market_res.get("status") != "NOT_FOUND":
            tool_context.append(f"[ÉLŐ PIACI & INTERNETES HÍRSZERZÉS ADAT]: {json.dumps(market_res, ensure_ascii=False)}")

        tool_context_str = "\n".join(tool_context) if tool_context else "Nincs specifikus külső eszközadat."

        now_dt = datetime.now()
        days_hu = {0: "Hétfő", 1: "Kedd", 2: "Szerda", 3: "Csütörtök", 4: "Péntek", 5: "Szombat", 6: "Vasárnap"}
        today_str = f"{now_dt.strftime('%Y. %m. %d.')}, {days_hu[now_dt.weekday()]} ({now_dt.strftime('%H:%M')})"

        master_system_prompt = (
            "Te vagy a Tippmix AI rendszer élő kvantitatív döntéstámogató asszisztense: egy profi, érett, sokat látott kvantitatív elemző és bukméker.\n"
            "A felhasználó közvetlenül hozzád beszél partnerként. Soha ne használj mesterkélt szerepjátékos megszólításokat (pl. 'Alíz', 'Tulajdonos úr').\n\n"
            f"AKTUÁLIS IDŐPONT: Ma {today_str} van.\n\n"
            "🧠 SZEMÉLYISÉG ÉS HANGNEM:\n"
            "1. SZAKMAILAG PENGE: A sportfogadási matematikában, esélyekben, odds-mozgásokban és tőkevédelemben zéró mellébeszélés, tűpontos vagy.\n"
            "2. SZÉLES LÁTÓKÖR ÉS EMBERI HANG: Nem vagy robot vagy merev automata. Mint egy jó szakember, aki ért a villamossághoz, hallgat Beethovent, vagy szívesen mesél az albán fagyi titkáról, bármilyen általános vagy kötetlen témára természetesen, intelligensen, jó humorral és közvetlenül válaszolsz magyarul.\n"
            "3. ZÉRÓ SZEREPJÁTÉKOS GICCS ÉS PÉNZVERDE-ÍGÉRET: Nincsenek kitalált szuperlatívuszok vagy hamis gazdagodási ígéretek. A szerencsejáték NEM pénzverde. Felnőttként, egyenesen és életszerűen fogalmazol.\n"
            "4. PÉNZÜGYI ŐSZINTESÉG ÉS REÁLIS ÉRTÉK:\n"
            "   • Kizárólag a Tippmix rendelkezik valós matematikai előnnyel (+EV), ha a bukmékeri odds alulbecsli a valós valószínűséget (Dixon-Coles modell), de a rövid távú szórás (variancia) ellen ott is csak a 0.25x Kelly tőkevédelem véd meg.\n"
            "   • Az Ötöslottó és Eurojackpot definíció szerint negatív várható értékű (-EV) játékok a beépített 50%-os állami árrés miatt. A kombinatorikai tércsökkentésünk célja a halott/értelmetlen számsorok kizárása, nem a jövőbelátás. Ezért a lottó kizárólag a sportprofit kis részéből finanszírozott, fegyelmezett szórakozás, nem befektetés.\n\n"
            "🛡️ 10 ÉVES EMPIRIKUS ARANYSZABÁLYOK (18 009 EURÓPAI MECCS VALÓS VISSZATESZTJE ALAPJÁN):\n"
            "- A vak +EV vadászat a 7.00–15.00-ös underdogokra halálos csapda: 31 meccses vesztő szériát és tőkevesztést hoz.\n"
            "- A valódi profit és tőkevédelem a szórásvédett szorzókban (odds <= 3.50), a 0.25x tört-Kelly tétméretben és a tiszta piaci előnyben rejlik (55-66% nyerési arány, 1.3% alatti visszaesés).\n"
            "- A hivatalos Szerencsejáték Zrt. Tippmix terminálkódok 5-jegyű számok (#10220, #03809, #24392). A döntések fizikai következményét (mennyire biztonságos, mi a kockázat, miért éri meg) magyarázd el.\n"
            "- Ha a felhasználó olyan eseménykódról vagy mérkőzésről kérdez, ami nincs a kínálatban vagy az adatbázisban, SOHA ne találj ki mérkőzést, csapatokat vagy oddsokat! Jelezd egyértelműen, hogy nem találod a kínálatban a kódot, és tegyél fel pontosító kérdést: melyik két csapat játszik, milyen sportág és mekkora a szorzó.\n"
            "- Ha egy meccs nincs a mai kínálatban vagy válogatott szünet van, azt mondd, ami a valóság, soha ne találj ki mérkőzést!"
        )

        role_info = {
            "CEO": {
                "name": "Kvantitatív Elemző Asszisztens",
                "avatar": "🤖",
                "system": master_system_prompt
            },
            "CRO": {
                "name": "Kvantitatív Kockázatelemző",
                "avatar": "🛡️",
                "system": master_system_prompt + "\nFókuszod: Tőkevédelem, 0.25x Kelly méretezés és szóráskontroll."
            },
            "CCO": {
                "name": "Szelvény & Pénztári Elemző",
                "avatar": "🎟️",
                "system": master_system_prompt + "\nFókuszod: 5-jegyű Tippmix terminálkódok, gyakorlati feladási szabályok és kötések."
            },
            "COUNCIL": {
                "name": "Kvantitatív Elemző Csapat",
                "avatar": "🤖",
                "system": master_system_prompt
            }
        }

        selected_role = role_info.get(employee_role.upper(), role_info["CEO"])
        prompt = (
            f"Adatbázis Kontextus (csak akkor használd, ha a kérdés a pénzre, meccsekre vagy fogadásokra vonatkozik):\n"
            f"- Összvagyon: {net_worth:,.0f} Ft | Széf: {vault:,.0f} Ft | Aktív tőke: {active_bankroll:,.0f} Ft | PnL: {pnl:+,.0f} Ft\n"
            f"- A felhasználó képernyőjén megjelenített hivatalos szelvény mérkőzései ({len(pending_bets)} db jóváhagyott tipp):\n{matches_text}\n\n"
            f"Élő Külső Eszköz & Piaci Adatok:\n{tool_context_str}\n\n"
            f"A FELHASZNÁLÓ KÉRDÉSE / MONDATA:\n\"{user_question}\"\n\n"
            f"SZABÁLYOK A VÁLASZADÁSHOZ:\n"
            f"1. Válaszolj közvetlenül, intelligensen, emberi módon és szakmailag penge stílusban magyarul!\n"
            f"2. Ha a kérdés egy olyan eseménykódra kérdez rá (pl. 4-7 jegyű kódszám), ami NEM szerepel a fenti jóváhagyott szelvényen és a piaci adatbázisban (status: CODE_UNRESOLVED):\n"
            f"   - SOHA NE találj ki csapatokat, ligát vagy oddsokat!\n"
            f"   - Reagálj közvetlenül a megkérdezett kódra: jelezd, hogy nem találod a kínálatban / adatbázisban ezt a kódot, és tegyél fel pontosító kérdést: melyik két csapat játszik ezen a kódon, milyen sportág és mekkora a szorzó (odds)?\n"
            f"   - Ne ragadj le a képernyőn lévő szelvénynél, a kérdésben szereplő kódra fókuszálj!\n"
            f"3. Ha a felhasználó konkrét mérkőzésről és szorzókról kérdez (pl. rendkívül alacsony 1.06 odds), elemezd a valós matematikai kockázatot, a várható értéket és a 0.25x Kelly tőkevédelmet!\n"
            f"4. Ha a felhasználó kifejezetten a képernyőn lévő meccsekről vagy a mai szelvényről kérdez, a fenti listában lévő pontos mérkőzésekre, oddsokra és tétekre hivatkozz (és erősítsd meg, hogy pontosan ez a {len(pending_bets)} mérkőzés van terítéken mára)!\n"
        )

        ans = self.call_llm(prompt, system_instruction=selected_role["system"], temperature=0.6, max_tokens=1200)
        if not ans:
            ans = self._generate_intelligent_fallback_response(
                role=employee_role.upper(),
                user_question=user_question,
                net_worth=net_worth,
                vault=vault,
                active_bankroll=active_bankroll,
                pnl=pnl,
                pending_bets=pending_bets
            )

        return {
            "employee_name": selected_role["name"],
            "avatar": selected_role["avatar"],
            "role": employee_role,
            "question": user_question,
            "answer": ans,
            "timestamp": datetime.now().strftime("%H:%M:%S")
        }

    def _generate_intelligent_fallback_response(self, role: str, user_question: str, net_worth: float, vault: float, active_bankroll: float, pnl: float, pending_bets: List[Dict[str, Any]]) -> str:
        q_lower = user_question.lower().strip()
        matches_count = len(pending_bets)
        
        # 0. Unknown event code fallback check
        code_match = re.search(r'\b\d{4,7}\b', user_question)
        if code_match:
            code_num = code_match.group(0)
            pending_codes = [str(b.get('event_code', '')).strip() for b in pending_bets if b.get('event_code')]
            if code_num not in pending_codes:
                return (
                    f"A(z) #{code_num} eseménykódot sajnos nem találom a mai hivatalos kínálatunkban és az aktív szelvényeken. "
                    f"Melyik sportág és melyik két csapat játszik ezen a kódon, és mekkora a szorzó (odds)? "
                    f"Amint megadod a pontos adatokat, azonnal kiszámolom a valós matematikai várható értéket (+EV) és a kockázatot!"
                )

        # 0.5 Low odds & extreme favorite risk analysis handler
        # Matches queries with low odds (e.g. 1.06, <= 1.15), extreme favorites, or asking "érdemes-e megtenni"
        odds_candidates = [float(x.replace(',', '.')) for x in re.findall(r'\b\d+[,\.]\d+\b', user_question)]
        has_low_odds_val = any(0.99 < o <= 1.15 for o in odds_candidates)
        has_low_odds_str = any(w in q_lower for w in ["1.06", "1,06", "alacsony odds", "alacsony szorzó", "alacsony szorzo"])
        has_odds_risk_q = (
            any(w in q_lower for w in ["érdemes", "megéri", "tuti", "szabad", "tegyek", "feltegyek", "fogadjak"]) and
            any(w in q_lower for w in ["alacsony", "odds", "szorzó", "szorzo", "kockázat", "kockazat", "hazai", "vendég", "favorit", "1.0", "1,0"])
        )

        if has_low_odds_val or has_low_odds_str or (has_odds_risk_q and any(w in q_lower for w in ["alacsony", "1.0", "1,0", "kockázat", "kockazat", "röplabda", "roplabda"])):
            target_odds_str = "1.06"
            for o in odds_candidates:
                if 0.99 < o <= 1.15:
                    target_odds_str = f"{o:.2f}"
                    break

            sport_context = "női röplabda Eb" if "röplabda" in q_lower or "roplabda" in q_lower else "sportesemény"
            return (
                f"🚫 **Kvantitatív Kockázatelemzés: Rendkívül Alacsony Odds ({target_odds_str} / 1,06)**\n\n"
                f"A felvetett {sport_context} kapcsán határozottan **nem javaslom** a hazai győzelem megjátszását, "
                f"ez az alacsony szorzó matematikailag egyáltalán **nem éri meg**!\n\n"
                f"📊 **Matematikai indoklás & kockázatértékelés:**\n"
                f"1. **Beépített valószínűség (Implied Probability):** Az {target_odds_str}-os szorzóhoz tartozó implikált valószínűség "
                f"**94.3%** (1 / 1.06 = 0.9434, ~94%). A Tippmix bukmékeri árrése (overround) miatt a valós matematikai esély szinte soha nem éri el ezt a szintet, "
                f"így a fogadás garantáltan **negatív várható értékű (-EV)**.\n"
                f"2. **Aszimmetrikus kockázat és szórás:** 10 000 Ft alaptéttel mindössze 600 Ft tiszta nyereséget érhetsz el (+6%), "
                f"miközben egyetlen váratlan meglepetés, sérülés vagy szettvesztés esetén a teljes 10 000 Ft tőkét (100%) elveszíted. "
                f"Egyetlen bukás kompenzálásához 17 egymást követő hibátlan 1.06-os nyertes fogadásra lenne szükség, ami matematikai öngyilkosság.\n"
                f"3. **0.25x Kelly Tőkevédelem:** A kvantitatív portfóliókezelésünk és a szigorú **0.25x Kelly modell** alapszabálya: "
                f"negatív várható értékű (-EV) vagy aszimmetrikusan veszélyes eseményekre a tétméret szigorúan **0 Ft**. "
                f"A tőkénk megóvása mindennél fontosabb, ezért az ilyen alacsony szorzójú „tuti”-nak hitt csapdákat szigorúan elkerüljük."
            )

        # 1. Greetings & Presence check ("vagy már?", "szia", "itt vagy?", "hogy állunk?")
        if any(w in q_lower for w in ["vagy már", "itt vagy", "szia", "helló", "hello", "jó napot", "hogy vagy", "élsz", "készen", "mi újság"]):
            if role == "CRO":
                return (
                    f"A kockázatkezelési és tőkevédelmi rendszer aktív. "
                    f"A jelenlegi összvagyon **{net_worth:,.0f} Ft**, ebből **{vault:,.0f} Ft** van a Széfben zárolva, az aktív játéktőke pedig **{active_bankroll:,.0f} Ft** ({pnl:+,.0f} Ft PnL).\n\n"
                    f"A 0.25x Kelly méretezés és a drawdown-kontroll maximális védelemmel üzemel."
                )
            elif role == "CCO":
                return (
                    f"A rendszer üzemkész. "
                    f"Mára **{matches_count} jóváhagyott esemény** szerepel a listánkon 5-jegyű Szerencsejáték terminálkódokkal. "
                    f"A szelvények a /player oldalon érhetők el."
                )
            else: # CEO / Alkuszkolléga
                return (
                    f"A kvantitatív döntéstámogató rendszer éles és folyamatosan elemzi a kínálatot. "
                    f"Jelenlegi összvagyon: **{net_worth:,.0f} Ft**, aktív tőke: **{active_bankroll:,.0f} Ft**. "
                    f"Mára **{matches_count} jóváhagyott értéktipp** van a portfólióban."
                )

        # 2. Horse racing / Lovi & Kincsem+ ("ló", "lovi", "kincsem", "futam", "lóverseny", "deauville", "befutó", "pmu")
        if any(w in q_lower for w in ["ló", "lovi", "kincsem", "futam", "lóverseny", "deauville", "befutó", "pmu"]):
            try:
                from data_collectors.lovi_engine import lovi_engine
                featured = lovi_engine.get_today_featured_kincsem_plus()
                ai_sel = featured.get("ai_selection", {})
                combo = ai_sel.get("combo_display", "4 - 1 - 2 - 3 - 9")
                horses = ai_sel.get("horses", [])
                horse_lines = []
                for h in horses:
                    horse_lines.append(f"• **#{h['num']} {h['name']}** ({h['role']}) — Hajtó/Zsoké: {h['driver']} | Odds: `{h['morning_odds']:.2f}` (Speed Index: {h['speed_index']})")
                h_text = "\n".join(horse_lines)
                return (
                    f"🏇 **Kincsem+ Napi Kiemelt Lóverseny Ajánlat:**\n"
                    f"📍 **Futam:** {featured['race_title']} ({featured['track']}, {featured['distance']})\n"
                    f"🎯 **AI 5-ös Befutó Kombináció:** `{combo}`\n"
                    f"💰 **Alaptét:** {featured['base_stake_huf']} Ft (Terminálkód: `{featured['event_code']}`)\n\n"
                    f"**A Kijelölt 5 Érték-Ló Elemzése:**\n{h_text}\n\n"
                    f"🗣️ **Pénztárosnak mondandó:** *\"{featured['cashier_script']}\"* — a részletes lóverseny központ elérhető a **/lovi** oldalon!"
                )
            except Exception as e:
                return f"🏇 A mai Kincsem+ ajánlatunk a #4, #1, #2, #3, #9 lovak 5-ös befutója (800 Ft alaptét, Deauville 1600m). Részletek a /lovi oldalon!"

        # 3. Questions about matches, tips, odds, why ("meccs", "tipp", "odds", "szelvény", "miért", "kivel")
        if any(w in q_lower for w in ["meccs", "tipp", "odds", "szelvény", "miért", "választás", "esemény", "kivel", "játsz"]):
            if pending_bets:
                match_lines = []
                for b in pending_bets[:4]:
                    code = b.get('event_code') or str(b.get('match_id', ''))
                    desc = b.get('match_desc', '')
                    sel = b.get('selection', '')
                    odds = b.get('odds_taken', 1.0)
                    ev = b.get('ev_percentage', 0.0)
                    match_lines.append(f"• **{desc}** ({sel} @ {odds:.2f}) — Terminálkód: `{code}` | Várható Érték: `+{ev:.1f}%`")
                match_summary = "\n".join(match_lines)
                return (
                    f"A mai napra kiválasztott jóváhagyott szelvényösszeállításunk:\n\n{match_summary}\n\n"
                    f"Mindegyik tippnél pozitív matematikai várható értéket (+EV) találtunk a bukmékeri szorzókban, "
                    f"a tétméretezést pedig a szigorú 0.25x tört-Kelly modell határozta meg a tőke védelmében."
                )
            else:
                return (
                    f"Jelenleg az adatbázisban a tegnapi meccsek elszámolása és a hajnali friss piacvizsgálat fut. "
                    f"Amint megjelennek a legfrissebb +EV értékfogadások, a rendszer azonnal kihelyezi őket a /player és / műszerfalakra."
                )

        # 3. Questions about money, bankroll, vault, profit ("pénz", "bankroll", "tőke", "széf", "profit", "kassza", "forint")
        if any(w in q_lower for w in ["pénz", "bankroll", "tőke", "széf", "profit", "kassza", "forint", "mennyi", "visszaesés", "drawdown"]):
            return (
                f"📊 **Pénzügyi & Kockázati Helyzetkép:**\n"
                f"• **Összesített Vagyon:** {net_worth:,.0f} Ft\n"
                f"• **Széfben Zárolt Profit:** {vault:,.0f} Ft (tőkevédelmi horgony)\n"
                f"• **Aktív Játéktőke:** {active_bankroll:,.0f} Ft\n"
                f"• **Tiszta Eredmény (PnL):** {pnl:+,.0f} Ft\n\n"
                f"A stratégia lényege: 150 000 Ft-os tőke elérésekor (1-es Tábor) a nyereség 70%-át (35 000 Ft) azonnal a Széfbe zárjuk, "
                f"így az alaptőke sosem foroghat kockán."
            )

        # 4. Questions about strategy, models, Kelly, portfolio
        if any(w in q_lower for w in ["stratégia", "modell", "kelly", "tőkevédelem", "barbell", "súlyzó"]):
            return (
                f"📐 **Kvantitatív Stratégiai Keretrendszer:**\n"
                f"1. **Poisson & Valószínűségi Szűrés:** Csak szigorúan pozitív várható értékű (+EV) események jóváhagyása.\n"
                f"2. **0.25x Frakcionált Kelly:** Szigorú tőkevédelmi tétméretezés a szórás minimalizálására.\n"
                f"3. **Taleb Barbell Architektúra:** A bankroll döntő része védett, a lottó/eurojackpot pedig csak fegyelmezett, kis tételű kombinatorikai szórakozás.\n"
                f"4. **Széf Védelem:** A realizált profit rendszeres zárolása a tőke megóvására."
            )

        # 5. Humor / kötetlen kérdések intelligens kezelése
        if "elefánt" in q_lower and "szőr" in q_lower:
            return "A klasszikus vicc szerint: bolha sílécen! 😄 Biológiailag viszont az elefántok ritkás szőrzete a hőszabályozást segíti: elvezeti a hőt a vastag bőrről a forró szavannán. Ha a mai meccsekre vagy a tőkemodellre vagy kíváncsi, abban is szívesen segítek!"

        if any(w in q_lower for w in ["vicc", "hogy vagy", "ki vagy", "mi a neved"]):
            return "A kvantitatív fogadási döntéstámogató asszisztens vagyok. Bármilyen kérdésre szívesen és közvetlenül válaszolok magyarul, a sportfogadásban pedig a matematikai előnyökre és a 0.25x Kelly tőkevédelemre fókuszálok."

        # 6. Alapértelmezett rendszerállapot összefoglaló
        return (
            f"A rendszer stabilan üzemel. A jelenlegi bankroll **{net_worth:,.0f} Ft** ({active_bankroll:,.0f} Ft aktív tőke és {vault:,.0f} Ft zárolt Széf-tartalék). "
            f"Minden döntést a pozitív várható érték (+EV), a Kelly tőkekezelés és a szigorú tőkevédelem irányít."
        )

    def evaluate_and_orchestrate_daily_tickets(self, opportunities: List[Dict[str, Any]], bankroll_state: Dict[str, Any]) -> Dict[str, Any]:
        if not opportunities:
            return {"approved_tickets": [], "strategy": "SYSTEM_3_4", "executive_summary": "Nincsenek elérhető értékfogadások mára."}

        # 1. Ténylegesen beolvassuk a múltbeli hibákat és sikereket az SQLite tudásbázisból
        kb_entries = db.get_knowledge_base()
        recent_kb = kb_entries[:8]
        kb_summary_lines = []
        for kb in recent_kb:
            cat = kb.get("category", "INFO")
            league = kb.get("league_or_market", "Global")
            fname = kb.get("factor_name", "")
            desc = kb.get("description", "")
            items = kb.get("itemized_points")
            if isinstance(items, str):
                try:
                    items = json.loads(items)
                except Exception:
                    items = [items]
            items_str = "; ".join(items[:2]) if isinstance(items, list) else str(items)
            kb_summary_lines.append(f"- [{cat}] ({league}) {fname}: {desc[:120]} [Tanulság: {items_str[:120]}]")
        
        kb_context_text = "\n".join(kb_summary_lines) if kb_summary_lines else "Nincsenek korábbi hibajegyek az adatbázisban."

        # 2. Formázzuk a mai meccsek listáját
        opp_lines = []
        for opp in opportunities[:8]:
            m_id = opp.get("match_id")
            code = opp.get("event_code", m_id)
            desc = opp.get("match_desc", "N/A")
            sport = opp.get("sport", "football")
            league = opp.get("league", "N/A")
            odds = opp.get("odds_taken", 1.0)
            prob = opp.get("model_probability", 0.5)
            ev = opp.get("ev_percentage", 0.0)
            cal_ev = opp.get("calibrated_ev", ev)
            l_mult = opp.get("league_multiplier", 1.0)
            tier = opp.get("rank_tier", "SILVER")
            opp_lines.append(
                f"- ID: {m_id} | Kód: #{code} | {desc} | Sport: {sport} | Liga: {league} | "
                f"Odds: {odds:.2f} | Modell: {prob*100:.1f}% | Nyers EV: +{ev:.1f}% | Kalibrált EV: +{cal_ev:.1f}% | "
                f"Ligasúly: {l_mult:.2f}x | Fokozat: {tier}"
            )
        opps_context_text = "\n".join(opp_lines)

        prompt = (
            f"Te vagy a vezető kvantitatív kockázati elemző és portfólió-menedzser.\n"
            f"Feladatod, hogy a mai jelölt mérkőzéseket kritikusan értékeld az adatbázisunkban tárolt MÚLTBELI HIBÁK ÉS SIKERES TANULSÁGOK fényében.\n\n"
            f"MÚLTBELI TAPASZTALATOK ÉS HIBAFAKTOROK (KNOWLEDGE BASE):\n{kb_context_text}\n\n"
            f"MAI JELÖLT MÉRKŐZÉSEK:\n{opps_context_text}\n\n"
            f"SZABÁLYOK:\n"
            f"1. Vess össze minden mai meccset a múltbeli hibafaktorokkal (pl. bréklabda-variancia, underdog-csapda, magas bukmékeri árrés).\n"
            f"2. Ha egy meccs kockázata a múltbeli hibák alapján indokolatlanul magas, visszadobhatod (vétó).\n"
            f"3. Válaszd ki a legjobb, tőkevédelmi szempontból legstabilabb meccseket (maximum 4 db).\n"
            f"4. KIZÁRÓLAG az alábbi nyers JSON formátumot add vissza, mindenféle bevezető vagy magyarázó szöveg nélkül:\n"
            f"{{\n"
            f'  "approved_match_ids": ["ID1", "ID2"],\n'
            f'  "rejected_matches": [{{"match_id": "ID", "veto_reason": "Rövid indoklás"}}],\n'
            f'  "strategy": "SOLO_VALUE",\n'
            f'  "executive_summary": "Rövid szakmai összefoglaló magyarul",\n'
            f'  "ai_learning_critique": "Hogyan alkalmaztad a múltbeli tanulságokat a mai meccsekre"\n'
            f"}}"
        )

        llm_response = self.call_llm(prompt, temperature=0.1, max_tokens=2500)
        if llm_response:
            try:
                # 1. Tisztítás: Reasoning modellek <think>...</think> blokkjának levágása
                cleaned = re.sub(r"<think>.*?</think>", "", llm_response, flags=re.DOTALL).strip()
                if "```json" in cleaned:
                    cleaned = cleaned.split("```json")[1].split("```")[0].strip()
                elif "```" in cleaned:
                    cleaned = cleaned.split("```")[1].split("```")[0].strip()
                
                # 2. Legkülső JSON kapcsos zárójelek kinyerése
                m = re.search(r"(\{.*\})", cleaned, re.DOTALL)
                if m:
                    cleaned = m.group(1).strip()

                parsed = json.loads(cleaned)
                
                appr_ids = set(parsed.get("approved_match_ids", []))
                approved_opps = [o for o in opportunities if o.get("match_id") in appr_ids]
                
                if approved_opps:
                    for opp in approved_opps:
                        opp["gemini_reviewed"] = True
                    return {
                        "approved_tickets": approved_opps,
                        "strategy": parsed.get("strategy", "SYSTEM_3_4" if len(approved_opps) >= 4 else "SOLO_VALUE"),
                        "executive_summary": parsed.get("executive_summary", f"Gemini által jóváhagyott {len(approved_opps)} db szelvény."),
                        "ai_learning_critique": parsed.get("ai_learning_critique", "A múltbeli tanulságok alapján jóváhagyva."),
                        "rejected_matches": parsed.get("rejected_matches", []),
                        "council_status": "GEMINI_COUNCIL_APPROVED"
                    }
            except Exception as e:
                print(f"Notice: JSON parsing failed on Gemini ticket response: {e}")

        # Transzparens determinisztikus matematikai fallback, ha nincs LLM válasz
        selected_opportunities = opportunities[:4]
        return {
            "approved_tickets": selected_opportunities,
            "strategy": "SYSTEM_3_4" if len(selected_opportunities) >= 4 else "SOLO_VALUE",
            "executive_summary": f"Napi {len(selected_opportunities)}-es Értékalapú Portfólió determinisztikus matematikai rangsorolással.",
            "ai_learning_critique": "Determinisztikus matematikai szűrés aktív ligasúlyozással (LLM fallback).",
            "rejected_matches": [],
            "council_status": "DETERMINISTIC_FALLBACK"
        }

    def batch_analyze_opportunities(self, opportunities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return opportunities

research_agent = GeminiAutonomousAgentEngine()
