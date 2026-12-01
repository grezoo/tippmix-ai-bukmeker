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
        all_pending = db.get_playable_pending_bets(buffer_minutes=5) or db.get_pending_bets()
        now_str = datetime.now().strftime("%Y.%m.%d")

        if package_type == "daily":
            pending = all_pending[:4]
            title_str = f"🎯 *NAPI TIPPMIX SZELVÉNYCSOMAG ({now_str})* 🎯"
            subtitle_str = "🌞 _Mai kiemelt játszható mérkőzések_"
            from strategy.bankroll_manager import bankroll_manager
            fresh_state = db.get_current_bankroll_summary()
            strat = bankroll_manager.determine_slip_strategy(fresh_state, pending)
            total_stake = strat.get("suggested_total_stake_huf", sum(p["stake_huf"] for p in pending))
        else:
            from database.db import db as _db
            pending = _db.get_recommended_matches(package_type="weekly") or []
            if len(pending) < 5:
                pending = _db.refresh_recommended_matches(package_type="weekly", limit=7) or pending
            title_str = f"🗓️ *HETI TIPPMIX NAGYSZELVÉNY ({now_str})* 🗓️"
            subtitle_str = "📅 _Hétvégi és heti csúcsrangadók (Péntek-Hétfő) kombinációja_"
            strat = {
                "badge": "5/7-ES HETI RENDSZERKÖTÉS (21 KOMBINÁCIÓ)",
                "cashier_instruction": "5/7-es kombináció a 7 mérkőzésre, alaptét 100 Ft (össztét: 2 100 Ft)",
                "reasoning": "Heti Nagyszelvény: 7 napok szerint eloszló rangadó. 5 meccs bejövetele esetén már nyerő, 7/7 esetén a szorzó meghaladja a 65.00-t!",
                "suggested_total_stake_huf": 2100.0
            }
            total_stake = 2100.0

        if not pending:
            return f"⚽ *Tippmix Ajánló ({now_str})*\n\nJelenleg nincsenek új nyitott ajánlott meccsek. Futtass egy új elemzési ciklust a friss meccsekért!"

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
            market_hu = p.get("bet_market", "1X2")
            sel = p.get("selection", "")
            if market_hu == "1X2":
                if sel == '1': sel_text = "1 (Hazai győzelem)"
                elif sel == 'X': sel_text = "X (Döntetlen)"
                elif sel == '2': sel_text = "2 (Vendég győzelem)"
                else: sel_text = sel
            elif market_hu == "OverUnder_2.5":
                sel_text = f"Gólszám 2.5: {'Több (Over)' if sel == 'Over' else 'Kevesebb (Under)'}"
            elif market_hu == "BTTS":
                sel_text = f"Mindkét csapat szerez gólt: {'Igen' if sel == 'Yes' else 'Nem'}"
            else:
                sel_text = f"{market_hu} -> {sel}"

            match_desc = p.get("match_desc") or f"{p.get('home_team', '?')} - {p.get('away_team', '?')}"
            league = p.get("league", "Sport")
            odds_val = float(p.get("odds_taken") or p.get("odds") or 1.0)
            prob_val = float(p.get("model_probability") or p.get("model_prob") or 0.0)
            stake_val = float(p.get("stake_huf") or 500.0)
            payout_val = float(p.get("potential_payout_huf") or (stake_val * odds_val))

            lines.append(
                f"*{idx}. {match_desc}*\n"
                f"   🔢 *Eseménykód (Gépbe írandó sorszám): #{code}*\n"
                f"   🏆 Liga: {league}\n"
                f"   👉 *TIPP: {sel_text}*\n"
                f"   📊 Szerencsejáték Odds: *{odds_val:.2f}* (Saját esély: {prob_val*100:.0f}%)\n"
                f"   💵 Javasolt tét: *{stake_val:,.0f} Ft* ➔ Nyeremény: *{payout_val:,.0f} Ft*\n"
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
# 📊 Kvantitatív Sportfogadási Jelentés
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
        Supports 'daily', 'weekly', and 'history' (results).
        """
        now_str = datetime.now().strftime("%m.%d")

        if package_type == "history":
            all_bets = db.get_all_bets(limit=10)
            settled = [b for b in all_bets if b.get("status") in ("WON", "LOST")]
            if not settled:
                return f"🏆 Tippmix AI Eredmények ({now_str})\nJelenleg nincs lezárt meccs.\n\n#tippmix #sportfogadás #eredmények"
            
            header = f"🏆 Tippmix AI Eredmények ({now_str})\n"
            match_lines = []
            for b in settled[:3]:
                code = b.get("event_code") or str(b.get("match_id", "")).replace("SZ_", "")
                desc = b["match_desc"]
                if " vs " in desc:
                    parts = desc.split(" vs ")
                    p1 = parts[0].split()[-1][:7]
                    p2 = parts[1].split()[-1][:7]
                    short_desc = f"{p1}-{p2}"
                else:
                    short_desc = desc[:12]
                
                score_str = f" {b['final_score']}" if b.get("final_score") else ""
                icon = "✅" if b["status"] == "WON" else "❌"
                match_lines.append(f"{icon} #{code} {short_desc}{score_str} ({b['profit_loss_huf']:+,.0f}Ft)")

            body = "\n".join(match_lines)
            footer = "\n\n🍀 Matematikai +EV Modell\n#tippmix #sportfogadás #tipp #eredmények"
            full_tweet = f"{header}\n{body}{footer}"
            return full_tweet[:280]

        # Daily / Weekly package mode
        all_pending = db.get_pending_bets()
        if not all_pending:
            all_pending = db.get_all_bets(limit=4)

        if not all_pending:
            return f"🤖 Tippmix AI Szelvény ({now_str})\nJelenleg nincs aktív meccs az algoritmusban.\n\n#tippmix #sportfogadás #AI"

        is_weekly = (package_type == "weekly")
        from strategy.bankroll_manager import bankroll_manager
        fresh_state = db.get_current_bankroll_summary()
        
        if is_weekly:
            raw_weekly = db.get_shadow_matches(sport="all", limit=50)
            valid_weekly = [m for m in raw_weekly if m.get("event_code") and len(str(m.get("event_code")).strip()) == 5][:5]
            pending = valid_weekly if valid_weekly else all_pending[:5]
            badge_title = "Heti Nagyszelvény (5/7)"
        else:
            pending = all_pending[:4]
            badge_title = "Napi Értékszelvény (+EV)"

        header = f"🤖 Tippmix AI ({now_str}) • {badge_title}\n"

        match_lines = []
        for p in pending[:4]:
            code = p.get("event_code") or str(p.get("match_id", "")).replace("SZ_", "")
            desc = p.get('match_desc') or f"{p.get('home_team', '')}-{p.get('away_team', '')}"
            if " vs " in desc:
                parts = desc.split(" vs ")
                p1 = parts[0].split()[-1][:7]
                p2 = parts[1].split()[-1][:7]
                short_desc = f"{p1}-{p2}"
            elif " - " in desc:
                parts = desc.split(" - ")
                p1 = parts[0].split()[-1][:7]
                p2 = parts[1].split()[-1][:7]
                short_desc = f"{p1}-{p2}"
            else:
                short_desc = desc[:14]
            
            sel = p.get("selection") or ("1" if p.get("odds_1", 1.0) <= p.get("odds_2", 99.0) else "2")
            odds = p.get("odds_taken") or (p.get("odds_1") if sel == "1" else p.get("odds_2", 1.5))
            match_lines.append(f"📌 #{code} {short_desc} 👉 {sel} (@{float(odds):.2f})")

        body = "\n".join(match_lines)
        link = "🔗 https://tippmix-ai-bukmeker.onrender.com/player"
        tags = "#tippmix #sportfogadás #tipp #szelvény"
        full_tweet = f"{header}{body}\n\n{link}\n{tags}"
        return full_tweet[:280]

    def generate_twitter_card_image(self, package_type: str = "daily") -> str:
        """
        Generates a modern 1200x675 HD betting slip card image for Twitter / X posts.
        """
        from PIL import Image, ImageDraw, ImageFont
        
        now_str = datetime.now().strftime("%Y.%m.%d")
        all_pending = db.get_pending_bets()
        
        if package_type == "history":
            all_bets = db.get_all_bets(limit=10)
            pending = [b for b in all_bets if b.get("status") in ("WON", "LOST")][:4]
            if not pending:
                pending = all_bets[:4]
            is_history_mode = True
        else:
            is_history_mode = False
            pending = all_pending[:4] if package_type == "daily" else all_pending[:6]
            if not pending:
                pending = db.get_all_bets(limit=4)

        from strategy.bankroll_manager import bankroll_manager
        fresh_state = db.get_current_bankroll_summary()
        strat = bankroll_manager.determine_slip_strategy(fresh_state, pending if pending else all_pending)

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
        title_main = "🏆 TIPPMIX AI LEZÁRT MECCSEREDMÉNYEK" if is_history_mode else "🤖 TIPPMIX AI QUANTITATIVE BETTING SLIP"
        draw.text((50, 40), title_main, fill="#ffffff", font=font_title)
        draw.text((50, 85), f"📅 Dátum: {now_str}  |  Kvantitatív Értékmodell (+EV)  |  Szerencsejáték.hu / Tippmix", fill="#94a3b8", font=font_sub)

        # AI Strategy Banner Box
        strat_badge_text = "EREDMÉNYEK" if is_history_mode else strat.get("badge", "SZIGORÚAN ÖNÁLLÓAN")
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
            score_extra = f"  [{p['final_score']}]" if p.get("final_score") else ""
            draw.text((230, y + 18), f"{p['match_desc']}{score_extra}", fill="#ffffff", font=font_card_title)
            draw.text((230, y + 54), f"🏆 {p['league']}  •  Piac: {p['bet_market']}", fill="#94a3b8", font=font_sub)

            if is_history_mode:
                is_won = p.get("status") == "WON"
                status_color = "#064e3b" if is_won else "#881337"
                status_outline = "#10b981" if is_won else "#f43f5e"
                draw.rounded_rectangle([width - 420, y + 20, width - 210, y + 90], radius=10, fill=status_color, outline=status_outline, width=1)
                draw.text((width - 405, y + 28), "EREDMÉNY", fill="#ffffff", font=font_footer)
                draw.text((width - 405, y + 48), "🏆 NYERT" if is_won else "❌ VESZTETT", fill="#34d399" if is_won else "#fb7185", font=font_card_title)
                
                # PnL
                pnl_str = f"{p['profit_loss_huf']:+,.0f} Ft"
                draw.text((width - 180, y + 22), "P&L", fill="#94a3b8", font=font_footer)
                draw.text((width - 180, y + 44), pnl_str, fill="#34d399" if is_won else "#fb7185", font=font_card_title)
            else:
                # Pick Box
                draw.rounded_rectangle([width - 420, y + 20, width - 210, y + 90], radius=10, fill="#064e3b", outline="#059669", width=1)
                draw.text((width - 405, y + 28), "TIPP / KIMENETEL", fill="#6ee7b7", font=font_footer)
                draw.text((width - 405, y + 48), f"👉 {p['selection']}", fill="#ffffff", font=font_card_title)

                # Odds Box
                draw.text((width - 180, y + 22), "SZORZÓ", fill="#94a3b8", font=font_footer)
                draw.text((width - 180, y + 44), f"{p['odds_taken']:.2f}", fill="#f59e0b", font=font_odds)

        # Footer
        draw.line([(50, height - 45), (width - 50, height - 45)], fill="#1e293b", width=1)
        draw.text((50, height - 35), "⚡ Generálva az Autonóm AI Bukméker által • Nem minősül pénzügyi tanácsadásnak", fill="#64748b", font=font_footer)
        draw.text((width - 250, height - 35), "Twitter / X: @grezoo", fill="#38bdf8", font=font_footer)

        out_path = self.export_dir / "twitter_slip.png"
        img.save(out_path, format="PNG")
        return str(out_path)

export_service = ExportService()

