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

    def generate_twitter_post_text(self, package_type: str = "daily") -> str:
        """
        Generates a viral, concise tweet strictly under 280 characters for free Twitter/X accounts.
        """
        all_pending = db.get_pending_bets()
        now_str = datetime.now().strftime("%m.%d")

        if not all_pending:
            return f"🤖 Tippmix AI Szelvény ({now_str})\nJelenleg nincs aktív meccs az algoritmusban.\n\n#tippmix #sportfogadás #AI"

        from strategy.bankroll_manager import bankroll_manager
        fresh_state = db.get_current_bankroll_summary()
        strat = bankroll_manager.determine_slip_strategy(fresh_state, all_pending)

        pending = all_pending[:4] if package_type == "daily" else all_pending[:6]
        header = f"🤖 Tippmix AI ({now_str}) • {strat.get('badge', 'Napi Szelvény')}\n"

        match_lines = []
        for p in pending[:3]:  # Top 3 matches to keep under 280 chars
            code = p.get("event_code") or str(p.get("match_id", "")).replace("SZ_", "")
            # Shorten match title (e.g., 'Sin. Kraus vs K. Muchova' -> 'Kraus-Muchova')
            desc = p['match_desc']
            if " vs " in desc:
                parts = desc.split(" vs ")
                p1 = parts[0].split()[-1][:8]
                p2 = parts[1].split()[-1][:8]
                short_desc = f"{p1}-{p2}"
            else:
                short_desc = desc[:14]
            match_lines.append(f"▫️ #{code} {short_desc} ➔ {p['selection']} @ {p['odds_taken']:.2f}")

        body = "\n".join(match_lines)
        footer = "\n\n🍀 Matematikai +EV Modell\n#tippmix #sportfogadás #tipp"

        full_tweet = f"{header}\n{body}{footer}"
        return full_tweet[:280]

    def generate_twitter_card_image(self, package_type: str = "daily") -> str:
        """
        Generates a modern 1200x675 HD betting slip card image for Twitter / X posts.
        """
        from PIL import Image, ImageDraw, ImageFont
        
        all_pending = db.get_pending_bets()
        pending = all_pending[:4] if package_type == "daily" else all_pending[:6]
        now_str = datetime.now().strftime("%Y.%m.%d")

        from strategy.bankroll_manager import bankroll_manager
        fresh_state = db.get_current_bankroll_summary()
        strat = bankroll_manager.determine_slip_strategy(fresh_state, pending)

        width, height = 1200, 675
        img = Image.new("RGBA", (width, height), color="#090d16")
        draw = ImageDraw.Draw(img)

        # Draw Gradient background / decorative accents
        for y in range(height):
            r = int(9 + (15 - 9) * (y / height))
            g = int(13 + (40 - 13) * (y / height))
            b = int(22 + (30 - 22) * (y / height))
            draw.line([(0, y), (width, y)], fill=(r, g, b))

        # Glowing corner accent
        draw.ellipse([width - 300, -100, width + 200, 400], fill=(6, 78, 59, 60))
        draw.ellipse([-100, height - 300, 400, height + 200], fill=(30, 58, 138, 50))

        # Fonts (fallback to default if ttf not found)
        try:
            font_title = ImageFont.truetype("segoeui.ttf", 34)
            font_sub = ImageFont.truetype("segoeui.ttf", 18)
            font_badge = ImageFont.truetype("segoeuib.ttf", 20)
            font_card_title = ImageFont.truetype("segoeuib.ttf", 22)
            font_card_sub = ImageFont.truetype("segoeui.ttf", 18)
            font_odds = ImageFont.truetype("segoeuib.ttf", 28)
            font_footer = ImageFont.truetype("segoeui.ttf", 16)
        except Exception:
            font_title = font_sub = font_badge = font_card_title = font_card_sub = font_odds = font_footer = ImageFont.load_default()

        # Header
        draw.text((50, 40), "🤖 TIPPMIX AI QUANTITATIVE BETTING SLIP", fill="#ffffff", font=font_title)
        draw.text((50, 85), f"📅 Dátum: {now_str}  |  Kvantitatív Értékmodell (+EV)  |  Szerencsejáték.hu / Tippmix", fill="#94a3b8", font=font_sub)

        # AI Strategy Banner Box
        strat_badge_text = strat.get("badge", "SZIGORÚAN ÖNÁLLÓAN")
        draw.rounded_rectangle([width - 480, 40, width - 50, 105], radius=12, fill="#064e3b", outline="#10b981", width=2)
        draw.text((width - 460, 58), f"AI: {strat_badge_text}", fill="#34d399", font=font_badge)

        # Matches cards (grid of 4 cards)
        card_start_y = 135
        card_height = 110
        gap = 15

        for idx, p in enumerate(pending[:4]):
            y = card_start_y + idx * (card_height + gap)
            code = p.get("event_code") or str(p.get("match_id", "")).replace("SZ_", "")
            
            # Card background
            draw.rounded_rectangle([50, y, width - 50, y + card_height], radius=14, fill="#0f172a", outline="#1e293b", width=1)

            # Gold Event Code Badge
            draw.rounded_rectangle([65, y + 16, 210, y + 50], radius=8, fill="#451a03", outline="#d97706", width=1)
            draw.text((75, y + 22), f"🔢 GÉPBE: #{code}", fill="#fbbf24", font=font_badge)

            # Match title & League
            draw.text((230, y + 18), f"{p['match_desc']}", fill="#ffffff", font=font_card_title)
            draw.text((230, y + 54), f"🏆 {p['league']}  •  Piac: {p['bet_market']}", fill="#94a3b8", font=font_sub)

            # Pick Box
            draw.rounded_rectangle([width - 420, y + 20, width - 210, y + 90], radius=10, fill="#064e3b", outline="#059669", width=1)
            draw.text((width - 405, y + 28), "TIPP / KIMENETEL", fill="#6ee7b7", font=font_footer)
            draw.text((width - 405, y + 48), f"👉 {p['selection']}", fill="#ffffff", font=font_card_title)

            # Odds Box
            draw.text((width - 180, y + 22), "SZORZÓ", fill="#94a3b8", font=font_footer)
            draw.text((width - 180, y + 44), f"{p['odds_taken']:.2f}", fill="#f59e0b", font=font_odds)

        # Footer
        draw.line([(50, height - 45), (width - 50, height - 45)], fill="#1e293b", width=1)
        draw.text((50, height - 35), "⚡ Generálva az Autonóm AI Bukméker & Könyvvizsgáló által • Nem minősül pénzügyi tanácsadásnak", fill="#64748b", font=font_footer)
        draw.text((width - 250, height - 35), "Twitter / X: @grezoo", fill="#38bdf8", font=font_footer)

        out_path = self.export_dir / "twitter_slip.png"
        img.save(out_path, format="PNG")
        return str(out_path)

export_service = ExportService()

