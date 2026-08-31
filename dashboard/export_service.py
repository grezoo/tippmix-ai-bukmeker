"""
Google Sheets, CSV & Messenger/WhatsApp Tipsheet Export Service
"""
import csv
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
import config
from database.db import db
from auditor.performance_metrics import performance_auditor

class ExportService:
    def __init__(self):
        self.export_dir = config.EXPORTS_DIR

    def export_bets_to_google_sheets_csv(self) -> Path:
        """
        Generates a CSV file optimized for direct import into Google Sheets / Excel.
        """
        all_bets = db.get_all_bets(limit=1000)
        file_path = self.export_dir / "google_sheets_bets_export.csv"

        fieldnames = [
            "Fogadás ID", "Eseménykód (Tippmix Sorszám)", "Dátum", "Mérkőzés", "Sport", "Bajnokság", "Piac",
            "Mit kell megtenni (Tipp)", "Szerencsejáték Odds", "Saját Esély (%)", "+EV Előny (%)",
            "Javasolt Tét (HUF)", "Várható Nyeremény (HUF)", "Státusz", "Nyereség/Veszteség (HUF)",
            "Kockázati Mód", "Érthető Indoklás"
        ]

        with open(file_path, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(fieldnames)
            for b in all_bets:
                code = b.get("event_code") or str(b.get("match_id", "")).replace("SZ_", "")
                writer.writerow([
                    b["id"],
                    code,
                    b["placed_at"],
                    b["match_desc"],
                    b["sport"],
                    b["league"],
                    b["bet_market"],
                    b["selection"],
                    f"{b['odds_taken']:.2f}",
                    f"{b['model_probability']*100:.1f}%",
                    f"+{b['ev_percentage']:.1f}%",
                    f"{b['stake_huf']:,.0f} Ft",
                    f"{b['potential_payout_huf']:,.0f} Ft",
                    b["status"],
                    f"{b['profit_loss_huf']:+,.0f} Ft" if b["status"] != "PENDING" else "-",
                    b.get("risk_mode", "auto"),
                    b.get("rationale", "")
                ])

        return file_path

    def generate_player_tipsheet_text(self, package_type: str = "daily") -> str:
        """
        Generates a clean, friendly WhatsApp / Messenger / SMS ready betting slip for the player.
        Supports both 'daily' (3-4 bets) and 'weekly' (5-7 bets) package modes.
        """
        all_pending = db.get_pending_bets()
        now_str = datetime.now().strftime("%Y.%m.%d")

        if package_type == "daily":
            pending = all_pending[:4]
            title_str = f"🎯 *NAPI TIPPMIX SZELVÉNYCSOMAG ({now_str})* 🎯"
            subtitle_str = "🌞 _Mai kiemelt játszható mérkőzések_"
        else:
            pending = all_pending[:7]
            title_str = f"🗓️ *HETI TIPPMIX NAGYSZELVÉNY ({now_str})* 🗓️"
            subtitle_str = "📅 _Hétvégi és heti csúcsrangadók kombinációja_"

        if not pending:
            return f"⚽ *Tippmix Ajánló ({now_str})*\n\nJelenleg nincsenek új nyitott ajánlott meccsek. Futtass egy új elemzési ciklust a friss meccsekért!"

        from strategy.bankroll_manager import bankroll_manager
        fresh_state = db.get_current_bankroll_summary()
        strat = bankroll_manager.determine_slip_strategy(fresh_state, pending)

        total_stake = strat.get("suggested_total_stake_huf", sum(p["stake_huf"] for p in pending))
        total_potential = sum(p["potential_payout_huf"] for p in pending)

        lines = [
            title_str,
            subtitle_str,
            f"\n🤖 *AI HIVATALOS DÖNTÉSE: {strat.get('badge', 'EGYES KÖTÉSEK')}*",
            f"👉 *Mit mondj a lottózóban:* _{strat.get('cashier_instruction', '')}_",
            f"💡 *AI Indoklás:* {strat.get('reasoning', '')}",
            f"\n💰 Javasolt össztét: *{total_stake:,.0f} Ft*",
            f"📌 Mérkőzések száma: *{len(pending)} db*",
            "━━━━━━━━━━━━━━━━━━━━━━\n"
        ]

        for idx, p in enumerate(pending, 1):
            code = p.get("event_code") or str(p.get("match_id", "")).replace("SZ_", "")
            market_hu = p['bet_market']
            if market_hu == "1X2":
                if p['selection'] == '1': sel_text = "1 (Hazai győzelem)"
                elif p['selection'] == 'X': sel_text = "X (Döntetlen)"
                elif p['selection'] == '2': sel_text = "2 (Vendég győzelem)"
                else: sel_text = p['selection']
            elif market_hu == "OverUnder_2.5":
                sel_text = f"Gólszám 2.5: {'Több (Over)' if p['selection'] == 'Over' else 'Kevesebb (Under)'}"
            elif market_hu == "BTTS":
                sel_text = f"Mindkét csapat szerez gólt: {'Igen' if p['selection'] == 'Yes' else 'Nem'}"
            else:
                sel_text = f"{p['bet_market']} -> {p['selection']}"

            lines.append(
                f"*{idx}. {p['match_desc']}*\n"
                f"   🔢 *Eseménykód (Gépbe írandó sorszám): #{code}*\n"
                f"   🏆 Liga: {p['league']}\n"
                f"   👉 *TIPP: {sel_text}*\n"
                f"   📊 Szerencsejáték Odds: *{p['odds_taken']:.2f}* (Saját esély: {p['model_probability']*100:.0f}%)\n"
                f"   💵 Javasolt tét: *{p['stake_huf']:,.0f} Ft* ➔ Nyeremény: *{p['potential_payout_huf']:,.0f} Ft*\n"
                f"   💡 _\"{p.get('rationale', '')}\"_\n"
            )

        lines.append("━━━━━━━━━━━━━━━━━━━━━━")
        lines.append("🍀 *Sok sikert a játékhoz!* (Készült az AI Kvantitatív Bukméker által)")

        return "\n".join(lines)

    def generate_email_markdown_summary(self) -> str:
        audit = performance_auditor.compute_full_audit()
        pending = db.get_pending_bets()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        text = f"""
# 📊 Kvantitatív Sportfogadási és Könyvvizsgálói Jelentés
**Dátum:** {now_str} | **Portfólió Kezelő:** Autonóm AI Bukméker Ügynök

---

### 💰 Pénzügyi és Tőke Áttekintés
- **Kezdő Tőke:** {audit['starting_bankroll_huf']:,.0f} Ft
- **Jelenlegi Egyenleg:** **{audit['current_bankroll_huf']:,.0f} Ft**
- **Szabad Tőke:** {audit['free_capital_huf']:,.0f} Ft
- **Lekötött Tőke:** {audit['locked_capital_huf']:,.0f} Ft
- **Összesített Profit:** **{audit['total_pnl_huf']:+,.0f} Ft**
- **Megtérülés (ROI):** **{audit['roi_percentage']:+.2f}%**
- **Nyerési Arány:** {audit['win_rate_percentage']:.1f}% ({audit['won_count']} nyertes / {audit['settled_bets_count']} lezárt)

---

### 🎯 Játszható Aktív Tippek ({len(pending)} db)
"""
        if not pending:
            text += "_Nincsenek aktív játszható meccsek ebben a pillanatban._\n"
        else:
            for p in pending:
                text += f"- **{p['match_desc']}** ({p['league']})\n"
                text += f"  - Mit kell megtenni: `{p['selection']}` ({p['bet_market']}) | Odds: **{p['odds_taken']:.2f}**\n"
                text += f"  - Javasolt Tét: **{p['stake_huf']:,.0f} Ft** | Várható nyeremény: **{p['potential_payout_huf']:,.0f} Ft**\n"
                text += f"  - Indoklás: _{p.get('rationale', '')}_\n\n"

        return text

export_service = ExportService()
