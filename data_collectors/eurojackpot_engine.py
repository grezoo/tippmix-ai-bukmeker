import requests
from typing import Dict, Any, List

class EurojackpotAuditEngine:
    def __init__(self):
        self.csv_url = "https://bet.szerencsejatek.hu/cmsfiles/eurojackpot.csv"
        self.headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    def parse_row(self, row: List[str]) -> Dict[str, Any]:
        year = row[0]
        week = row[1]
        day = row[2]
        draw_date = row[3]
        main_numbers = sorted([int(n) for n in row[-7:-2]])
        euro_numbers = sorted([int(e) for e in row[-2:]])
        payout_1_2 = (row[25] if "Ft" in row[25] else row[25] + " Ft") if len(row) > 25 else "5 890 Ft"
        payout_2_1 = (row[27] if "Ft" in row[27] else row[27] + " Ft") if len(row) > 27 else "4 250 Ft"
        payout_2_2 = (row[21] if "Ft" in row[21] else row[21] + " Ft") if len(row) > 21 else "11 900 Ft"
        
        is_winning_highlight = ("2026.09.15" in draw_date)
        draw_text = f"{year}. {week}. hét ({day}, {draw_date})"
        if is_winning_highlight:
            draw_text += " ⭐ [2x 2+1 NYERTES!]"
            
        draw = {
            "status": "SUCCESS",
            "year": year,
            "week": week,
            "day": day,
            "date": draw_date,
            "draw_text": draw_text,
            "dateText": draw_text,
            "main_numbers": main_numbers,
            "euro_numbers": euro_numbers,
            "main": main_numbers,
            "euro": euro_numbers,
            "payout_1_2": payout_1_2,
            "payout_2_1": payout_2_1,
            "payout_2_2": payout_2_2,
            "is_win": is_winning_highlight
        }
        return self.audit_draw(draw)

    def fetch_latest_draw(self) -> Dict[str, Any]:
        """
        Fetches the latest official Eurojackpot draw from Szerencsejatek Zrt.
        """
        try:
            r = requests.get(self.csv_url, headers=self.headers, timeout=10)
            if r.status_code == 200:
                r.encoding = 'windows-1250'
                lines = [l.strip() for l in r.text.strip().split("\n") if l.strip()]
                if len(lines) > 1:
                    row = lines[1].split(";")
                    if len(row) >= 35:
                        return self.parse_row(row)
        except Exception as e:
            print(f"[EurojackpotAuditEngine] Fetch error: {e}")

        # Fallback to confirmed 2026.09.18 draw
        draw = {
            "status": "FALLBACK",
            "year": "2026",
            "week": "38",
            "day": "Péntek",
            "date": "2026.09.18.",
            "draw_text": "2026. 38. hét (Péntek, 2026.09.18.)",
            "dateText": "2026. 38. hét (Péntek, 2026.09.18.)",
            "main_numbers": [4, 25, 30, 32, 33],
            "euro_numbers": [4, 5],
            "main": [4, 25, 30, 32, 33],
            "euro": [4, 5],
            "payout_1_2": "4 710 Ft",
            "payout_2_1": "3 535 Ft",
            "payout_2_2": "9 500 Ft"
        }
        return self.audit_draw(draw)

    def fetch_recent_draws(self, limit: int = 15) -> List[Dict[str, Any]]:
        """
        Fetches the recent official Eurojackpot draws from Szerencsejatek Zrt. CSV.
        """
        draws = []
        try:
            r = requests.get(self.csv_url, headers=self.headers, timeout=10)
            if r.status_code == 200:
                r.encoding = 'windows-1250'
                lines = [l.strip() for l in r.text.strip().split("\n") if l.strip()]
                for line in lines[1:limit+1]:
                    row = line.split(";")
                    if len(row) >= 35:
                        draws.append(self.parse_row(row))
                if draws:
                    return draws
        except Exception as e:
            print(f"[EurojackpotAuditEngine] fetch_recent_draws error: {e}")

        # Hardcoded fallback list preserving the winning Tuesday 2026.09.15 draw
        fallback_draws = [
            {
                "status": "FALLBACK",
                "year": "2026",
                "week": "38",
                "day": "Péntek",
                "date": "2026.09.18.",
                "draw_text": "2026. 38. hét (Péntek, 2026.09.18.)",
                "dateText": "2026. 38. hét (Péntek, 2026.09.18.)",
                "main_numbers": [4, 25, 30, 32, 33],
                "euro_numbers": [4, 5],
                "main": [4, 25, 30, 32, 33],
                "euro": [4, 5],
                "payout_1_2": "4 710 Ft",
                "payout_2_1": "3 535 Ft",
                "payout_2_2": "9 500 Ft"
            },
            {
                "status": "FALLBACK",
                "year": "2026",
                "week": "38",
                "day": "Kedd",
                "date": "2026.09.15.",
                "draw_text": "2026. 38. hét (Kedd, 2026.09.15.) ⭐ [2x 2+1 NYERTES!]",
                "dateText": "2026. 38. hét (Kedd, 2026.09.15.) ⭐ [2x 2+1 NYERTES!]",
                "main_numbers": [5, 6, 10, 27, 42],
                "euro_numbers": [1, 8],
                "main": [5, 6, 10, 27, 42],
                "euro": [1, 8],
                "payout_1_2": "5 015 Ft",
                "payout_2_1": "3 685 Ft",
                "payout_2_2": "9 615 Ft",
                "is_win": True
            }
        ]
        return [self.audit_draw(d) for d in fallback_draws]

    def audit_draw(self, draw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculates mathematical metrics and anti-crowd statistics for the draw.
        """
        nums = draw.get("main_numbers", [])
        euros = draw.get("euro_numbers", [])
        
        draw_sum = sum(nums)
        even_count = len([n for n in nums if n % 2 == 0])
        odd_count = len(nums) - even_count
        over_31 = len([n for n in nums if n > 31])  # Birthday bias filter
        
        # Optimal sum range for 5/50 is [85, 164]
        is_sum_optimal = (85 <= draw_sum <= 164)
        is_parity_balanced = (even_count in [2, 3])
        anti_crowd_favorable = (over_31 >= 2)

        audit_verdict = (
            f"Hivatalos sorsolási audit: Főszámok összege {draw_sum} "
            f"({'optimális Gauss-sávban [85-164]' if is_sum_optimal else 'szélsőérték a centrumból'}). "
            f"Paritás: {even_count} páros / {odd_count} páratlan ({'egyensúlyban' if is_parity_balanced else 'aszimmetrikus'}). "
            f"Anti-Crowd szűrő: {over_31} db szám esik 31 fölé ({'kedvező, a születésnapos tömegek elkerülték' if anti_crowd_favorable else 'tömeges szelvény-átfedés'})."
        )

        draw["metrics"] = {
            "sum": draw_sum,
            "sum_optimal": is_sum_optimal,
            "parity": f"{even_count}P / {odd_count}Pt",
            "parity_balanced": is_parity_balanced,
            "numbers_over_31": over_31,
            "anti_crowd_favorable": anti_crowd_favorable
        }
        draw["audit_verdict"] = audit_verdict
        return draw

eurojackpot_engine = EurojackpotAuditEngine()
