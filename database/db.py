"""
Database Manager & Repository Operations
"""
import sqlite3
import json
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
import config
from database.schema import init_db

class DatabaseManager:
    def __init__(self, db_path=None):
        self.db_path = db_path or config.DB_PATH
        init_db()
        self._ensure_migrations()

    def _ensure_migrations(self):
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("PRAGMA table_info(virtual_bets)")
                columns = [row[1] for row in cursor.fetchall()]
                if "schedule" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN schedule TEXT")
                if "event_code" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN event_code TEXT")
                if "final_score" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN final_score TEXT")
                if "radar_url" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN radar_url TEXT")
                if "betradar_id" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN betradar_id TEXT")
                if "is_live" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN is_live INTEGER DEFAULT 0")
                if "confirmed_by_user" not in columns:
                    cursor.execute("ALTER TABLE virtual_bets ADD COLUMN confirmed_by_user INTEGER DEFAULT 0")
                    cursor.execute("UPDATE virtual_bets SET confirmed_by_user = 1 WHERE status IN ('WON', 'LOST', 'VOID')")

                # Backfill virtual_bets schedule & radar from shadow_matches
                cursor.execute("""
                    UPDATE virtual_bets 
                    SET schedule = (
                        SELECT COALESCE(s.schedule, s.created_at) 
                        FROM shadow_matches s 
                        WHERE s.event_code = virtual_bets.event_code 
                           OR s.match_id = virtual_bets.match_id 
                        LIMIT 1
                    )
                    WHERE (schedule IS NULL OR schedule = '') AND event_code != 'EU_OPT'
                """)
                cursor.execute("""
                    UPDATE virtual_bets 
                    SET radar_url = (
                        SELECT s.radar_url 
                        FROM shadow_matches s 
                        WHERE s.event_code = virtual_bets.event_code 
                           OR s.match_id = virtual_bets.match_id 
                        LIMIT 1
                    )
                    WHERE (radar_url IS NULL OR radar_url = '') AND event_code != 'EU_OPT'
                """)
                cursor.execute("""
                    UPDATE virtual_bets 
                    SET betradar_id = (
                        SELECT s.betradar_id 
                        FROM shadow_matches s 
                        WHERE s.event_code = virtual_bets.event_code 
                           OR s.match_id = virtual_bets.match_id 
                        LIMIT 1
                    )
                    WHERE (betradar_id IS NULL OR betradar_id = '') AND event_code != 'EU_OPT'
                """)

                cursor.execute("PRAGMA table_info(shadow_matches)")
                shadow_cols = [row[1] for row in cursor.fetchall()]
                if "radar_url" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN radar_url TEXT")
                if "betradar_id" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN betradar_id TEXT")
                if "is_live" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN is_live INTEGER DEFAULT 0")
                if "is_recommended" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN is_recommended INTEGER DEFAULT 0")
                if "package_type" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN package_type TEXT")
                if "recommended_selection" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN recommended_selection TEXT")
                if "recommended_odds" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN recommended_odds REAL")
                if "is_placed" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN is_placed INTEGER DEFAULT 0")
                if "stake_huf" not in shadow_cols:
                    cursor.execute("ALTER TABLE shadow_matches ADD COLUMN stake_huf REAL")
                
                # Clean slate reset: start fresh from 100,000 HUF for live betting
                cursor.execute("CREATE TABLE IF NOT EXISTS system_state (key TEXT PRIMARY KEY, value TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
                cursor.execute("SELECT value FROM system_state WHERE key = 'clean_slate_2026_09_07'")
                clean_row = cursor.fetchone()
                if not clean_row:
                    cursor.execute("DELETE FROM virtual_bets")
                    cursor.execute("DELETE FROM bankroll_history")
                    cursor.execute("""
                        INSERT INTO bankroll_history (
                            bankroll_huf, free_capital_huf, locked_capital_huf,
                            total_pnl_huf, roi_percentage, drawdown_percentage,
                            event_type, notes, timestamp
                        ) VALUES (100000.0, 100000.0, 0.0, 0.0, 0.0, 0.0, 'CLEAN_SLATE_RESET', 'Tiszta lap indítás: 100 000 Ft éles alaptőke.', CURRENT_TIMESTAMP)
                    """)
                    cursor.execute("INSERT INTO system_state (key, value, updated_at) VALUES ('clean_slate_2026_09_07', 'DONE', CURRENT_TIMESTAMP)")
                    conn.commit()
                
                # Bug reports table for user feedback and error tracking
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS bug_reports (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        title TEXT,
                        description TEXT NOT NULL,
                        category TEXT DEFAULT 'Általános',
                        status TEXT DEFAULT 'OPEN',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        resolved_at TIMESTAMP,
                        resolution_notes TEXT
                    )
                """)

                # Lotto winning history table for permanent AI learning and verification
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS lotto_winning_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        game_type TEXT NOT NULL,
                        draw_date TEXT NOT NULL,
                        draw_week TEXT,
                        draw_text TEXT,
                        package_name TEXT NOT NULL,
                        ticket_id INTEGER NOT NULL,
                        played_main TEXT NOT NULL,
                        played_euro TEXT,
                        drawn_main TEXT NOT NULL,
                        drawn_euro TEXT,
                        hits_main INTEGER NOT NULL,
                        hits_euro INTEGER DEFAULT 0,
                        hit_numbers_main TEXT,
                        hit_numbers_euro TEXT,
                        tier_category TEXT NOT NULL,
                        tier_name TEXT NOT NULL,
                        payout_ft TEXT NOT NULL,
                        payout_amount REAL DEFAULT 0.0,
                        learning_features TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(game_type, draw_date, package_name, ticket_id)
                    )
                """)

                # Seed the confirmed 2026.09.15 Tuesday Optimum double win (#1 and #4)
                cursor.execute("""
                    INSERT OR IGNORE INTO lotto_winning_history (
                        game_type, draw_date, draw_week, draw_text,
                        package_name, ticket_id,
                        played_main, played_euro,
                        drawn_main, drawn_euro,
                        hits_main, hits_euro,
                        hit_numbers_main, hit_numbers_euro,
                        tier_category, tier_name,
                        payout_ft, payout_amount,
                        learning_features
                    ) VALUES 
                    (
                        'Eurojackpot', '2026.09.15.', '38', '2026. 38. hét (Kedd, 2026.09.15.)',
                        'Optimum', 1,
                        '[7, 11, 16, 27, 42]', '[7, 8]',
                        '[5, 6, 10, 27, 42]', '[1, 8]',
                        2, 1,
                        '[27, 42]', '[8]',
                        'XII.', '2+1',
                        '4 250 Ft', 4250.0,
                        '{"strategy": "Gauss_Sum_103", "pair": "27-42", "euro_pair": "7-8", "model_learning": "Bázisszámok 27 és 42 igazolva, Gauss 103 centrum"}'
                    ),
                    (
                        'Eurojackpot', '2026.09.15.', '38', '2026. 38. hét (Kedd, 2026.09.15.)',
                        'Optimum', 4,
                        '[11, 16, 27, 32, 42]', '[1, 5]',
                        '[5, 6, 10, 27, 42]', '[1, 8]',
                        2, 1,
                        '[27, 42]', '[1]',
                        'XII.', '2+1',
                        '4 250 Ft', 4250.0,
                        '{"strategy": "Gauss_Sum_128", "pair": "27-42", "euro_pair": "1-5", "model_learning": "Anti-crowd filter és 42-es bázisszám megerősítve"}'
                    )
                """)
                conn.commit()
        except Exception:
            pass

    def get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
        except Exception:
            pass
        return conn

    # --- Bug Reports & User Feedback ---
    def _get_persistent_bugs_path(self):
        from pathlib import Path
        return Path(__file__).resolve().parent.parent / "bug_reports_persistent.json"

    def add_bug_report(self, description: str, title: str = "", category: str = "Általános") -> int:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        report_id = None
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO bug_reports (title, description, category, status, created_at)
                    VALUES (?, ?, ?, 'OPEN', ?)
                """, (title or description[:40], description, category, now_str))
                conn.commit()
                report_id = cursor.lastrowid
        except Exception as e:
            print("Error inserting bug report to SQLite:", e)
        
        # Triple-save: SQLite + JSON + plain text log file
        try:
            p = self._get_persistent_bugs_path()
            reports_data = []
            if p.exists():
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        reports_data = json.load(f)
                except Exception:
                    reports_data = []
            
            new_id = report_id or (max([r.get("id", 0) for r in reports_data], default=0) + 1)
            entry = {
                "id": new_id,
                "title": title or description[:40],
                "description": description,
                "category": category,
                "status": "OPEN",
                "created_at": now_str,
                "resolved_at": None,
                "resolution_notes": None
            }
            reports_data.insert(0, entry)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(reports_data, f, ensure_ascii=False, indent=2)
            
            # Plain text log append
            log_path = p.parent / "bug_reports_log.txt"
            with open(log_path, "a", encoding="utf-8") as lf:
                lf.write(f"\n[{now_str}] #{new_id} [{category}] {title or description[:40]}\n{description}\n" + "-"*50 + "\n")

            if not report_id:
                report_id = new_id
        except Exception as e:
            print("Error saving bug report to persistent files:", e)
        
        return report_id or 1

    def get_bug_reports(self, status: str = None) -> List[Dict[str, Any]]:
        # Read from SQLite first
        sqlite_reports = []
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if status:
                    cursor.execute("SELECT * FROM bug_reports WHERE status = ? ORDER BY id DESC", (status,))
                else:
                    cursor.execute("SELECT * FROM bug_reports ORDER BY id DESC")
                sqlite_reports = [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            print("Error fetching bug reports from SQLite:", e)

        # Read from persistent JSON file as fallback/merge
        try:
            p = self._get_persistent_bugs_path()
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    json_reports = json.load(f)
                
                # Merge by ID to ensure nothing is lost
                existing_ids = {r.get("id") for r in sqlite_reports}
                for jr in json_reports:
                    if jr.get("id") not in existing_ids:
                        if status is None or jr.get("status") == status:
                            sqlite_reports.append(jr)
        except Exception as e:
            print("Error reading persistent JSON bug reports:", e)

        # Sort descending by id or created_at
        sqlite_reports.sort(key=lambda x: str(x.get("id", 0)), reverse=True)
        return sqlite_reports

    def resolve_bug_report(self, report_id: int, notes: str = ""):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE bug_reports 
                    SET status = 'RESOLVED', resolved_at = ?, resolution_notes = ?
                    WHERE id = ?
                """, (now_str, notes, report_id))
                conn.commit()
        except Exception as e:
            print("Error resolving bug report in SQLite:", e)

        try:
            p = self._get_persistent_bugs_path()
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    reports_data = json.load(f)
                for r in reports_data:
                    if r.get("id") == report_id:
                        r["status"] = "RESOLVED"
                        r["resolved_at"] = now_str
                        r["resolution_notes"] = notes
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(reports_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("Error updating persistent JSON bug reports:", e)

    # --- System State, Vault & Bankroll Management ---
    def get_vault_profit(self) -> float:
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT value FROM system_state WHERE key = 'vault_profit_huf'")
                row = cursor.fetchone()
                if row and row[0]:
                    return float(row[0])
        except Exception:
            pass
        return 0.0

    def deposit_to_vault(self, amount_huf: float, notes: str = "") -> float:
        current_vault = self.get_vault_profit()
        new_vault = current_vault + amount_huf
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO system_state (key, value, updated_at)
                    VALUES ('vault_profit_huf', ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
                """, (str(new_vault),))
                conn.commit()
        except Exception:
            pass
        self.record_bankroll_snapshot("VAULT_SKIM", notes or f"Transferred {amount_huf:,.0f} HUF to secure vault.")
        return new_vault

    def get_current_bankroll_summary(self) -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bankroll_history ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            vault_profit = self.get_vault_profit()
            
            if row:
                res = dict(row)
                total_pnl = float(res.get("total_pnl_huf", 0.0))
                total_net_worth = config.STARTING_BANKROLL + total_pnl
                active_bankroll = float(res.get("bankroll_huf", total_net_worth))
                
                res["vault_profit_huf"] = vault_profit
                res["active_bankroll_huf"] = active_bankroll
                res["total_net_worth_huf"] = total_net_worth
                return res
            
            # Initial setup if empty
            initial_state = {
                "timestamp": datetime.utcnow().isoformat(),
                "bankroll_huf": config.STARTING_BANKROLL,
                "active_bankroll_huf": config.STARTING_BANKROLL,
                "vault_profit_huf": 0.0,
                "total_net_worth_huf": config.STARTING_BANKROLL,
                "free_capital_huf": config.STARTING_BANKROLL,
                "locked_capital_huf": 0.0,
                "total_pnl_huf": 0.0,
                "roi_percentage": 0.0,
                "drawdown_percentage": 0.0,
                "event_type": "INITIAL_DEPOSIT",
                "notes": f"Initial capital allocated: {config.STARTING_BANKROLL:,.0f} HUF"
            }
            cursor.execute("""
                INSERT INTO bankroll_history (
                    bankroll_huf, free_capital_huf, locked_capital_huf,
                    total_pnl_huf, roi_percentage, drawdown_percentage, event_type, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                initial_state["bankroll_huf"],
                initial_state["free_capital_huf"],
                initial_state["locked_capital_huf"],
                initial_state["total_pnl_huf"],
                initial_state["roi_percentage"],
                initial_state["drawdown_percentage"],
                initial_state["event_type"],
                initial_state["notes"]
            ))
            conn.commit()
            return initial_state

    def record_bankroll_snapshot(self, event_type: str, notes: str = "") -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Calculate currently locked capital
            cursor.execute("SELECT COALESCE(SUM(stake_huf), 0.0) FROM virtual_bets WHERE status = 'PENDING'")
            locked = float(cursor.fetchone()[0])
            
            # Calculate total settled PnL
            cursor.execute("SELECT COALESCE(SUM(profit_loss_huf), 0.0) FROM virtual_bets WHERE status IN ('WON', 'LOST', 'VOID')")
            settled_pnl = float(cursor.fetchone()[0])

            vault_profit = self.get_vault_profit()
            total_net_worth = config.STARTING_BANKROLL + settled_pnl
            active_bankroll = max(1000.0, total_net_worth - vault_profit)
            free_capital = max(0.0, active_bankroll - locked)
            roi = ((total_net_worth - config.STARTING_BANKROLL) / config.STARTING_BANKROLL) * 100.0

            # Calculate Max Drawdown based on total net worth
            cursor.execute("SELECT MAX(bankroll_huf) FROM bankroll_history")
            peak_row = cursor.fetchone()
            peak_bankroll = float(peak_row[0]) if peak_row and peak_row[0] else total_net_worth
            peak = max(peak_bankroll, total_net_worth)
            drawdown = ((peak - total_net_worth) / peak) * 100.0 if peak > 0 else 0.0

            cursor.execute("""
                INSERT INTO bankroll_history (
                    bankroll_huf, free_capital_huf, locked_capital_huf,
                    total_pnl_huf, roi_percentage, drawdown_percentage, event_type, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                active_bankroll, free_capital, locked,
                settled_pnl, roi, drawdown, event_type, notes
            ))
            conn.commit()
            return {
                "bankroll_huf": active_bankroll,
                "active_bankroll_huf": active_bankroll,
                "vault_profit_huf": vault_profit,
                "total_net_worth_huf": total_net_worth,
                "free_capital_huf": free_capital,
                "locked_capital_huf": locked,
                "total_pnl_huf": settled_pnl,
                "roi_percentage": roi,
                "drawdown_percentage": drawdown
            }

    # --- Match Operations ---
    def upsert_match(self, match_data: Dict[str, Any]):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO matches (id, sport, league, home_team, away_team, start_time, match_type, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    sport=excluded.sport,
                    league=excluded.league,
                    start_time=excluded.start_time,
                    raw_data=excluded.raw_data
            """, (
                match_data["id"],
                match_data["sport"],
                match_data["league"],
                match_data["home_team"],
                match_data["away_team"],
                match_data["start_time"],
                match_data.get("match_type", "traditional"),
                json.dumps(match_data.get("raw_data", {}), default=str)
            ))
            conn.commit()

    def get_unsettled_matches(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM matches WHERE is_settled = 0 ORDER BY start_time ASC")
            return [dict(row) for row in cursor.fetchall()]

    def search_matches(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        query_clean = f"%{query.strip().lower()}%"
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM matches 
                WHERE LOWER(home_team) LIKE ? OR LOWER(away_team) LIKE ? OR LOWER(id) LIKE ? OR LOWER(league) LIKE ?
                ORDER BY start_time ASC LIMIT ?
            """, (query_clean, query_clean, query_clean, query_clean, limit))
            rows = cursor.fetchall()
            res = []
            for r in rows:
                d = dict(r)
                if d.get("raw_data"):
                    try:
                        d["raw_data"] = json.loads(d["raw_data"])
                    except Exception:
                        pass
                res.append(d)
            return res

    def set_match_result(self, match_id: str, score_home: int, score_away: int):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE matches 
                SET is_settled = 1, score_home = ?, score_away = ?
                WHERE id = ?
            """, (score_home, score_away, match_id))
            conn.commit()

    # --- Odds Operations ---
    def record_odds_snapshot(self, odds_data: Dict[str, Any]):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO odds_snapshots (match_id, bookmaker, market_type, selection, odds, implied_prob, vig_free_prob)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                odds_data["match_id"],
                odds_data["bookmaker"],
                odds_data["market_type"],
                odds_data["selection"],
                odds_data["odds"],
                odds_data.get("implied_prob", 1.0 / odds_data["odds"] if odds_data["odds"] > 0 else 0),
                odds_data.get("vig_free_prob", None)
            ))
            conn.commit()

    # --- Virtual Bets Operations ---
    def place_virtual_bet(self, bet_data: Dict[str, Any]) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Auto-resolve schedule, radar_url & betradar_id from shadow_matches if missing
            ecode = bet_data.get("event_code", str(bet_data.get("match_id", "")))
            cursor.execute("SELECT schedule, radar_url, betradar_id, is_live FROM shadow_matches WHERE event_code = ? OR match_id = ? LIMIT 1", (str(ecode), str(bet_data.get("match_id", ""))))
            row_r = cursor.fetchone()
            if row_r:
                if not bet_data.get("schedule"):
                    bet_data["schedule"] = row_r["schedule"]
                if not bet_data.get("radar_url"):
                    bet_data["radar_url"] = row_r["radar_url"]
                if not bet_data.get("betradar_id"):
                    bet_data["betradar_id"] = row_r["betradar_id"]
                if "is_live" not in bet_data:
                    bet_data["is_live"] = row_r["is_live"]

            cursor.execute("""
                INSERT INTO virtual_bets (
                    match_id, event_code, match_desc, sport, league, schedule, bet_market, selection,
                    odds_taken, model_probability, market_vig_free_prob, ev_percentage,
                    stake_huf, potential_payout_huf, status, rationale, math_reasoning, risk_mode,
                    confirmed_by_user, radar_url, betradar_id, is_live
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?)
            """, (
                bet_data["match_id"],
                bet_data.get("event_code", str(bet_data.get("match_id", ""))),
                bet_data["match_desc"],
                bet_data["sport"],
                bet_data["league"],
                bet_data.get("schedule"),
                bet_data["bet_market"],
                bet_data["selection"],
                bet_data["odds_taken"],
                bet_data["model_probability"],
                bet_data["market_vig_free_prob"],
                bet_data["ev_percentage"],
                bet_data["stake_huf"],
                bet_data["stake_huf"] * bet_data["odds_taken"],
                bet_data.get("rationale", ""),
                bet_data.get("math_reasoning", ""),
                bet_data.get("risk_mode", "auto"),
                bet_data.get("confirmed_by_user", 0),
                bet_data.get("radar_url", None),
                bet_data.get("betradar_id", None),
                int(bet_data.get("is_live", 0))
            ))
            bet_id = cursor.lastrowid
            conn.commit()
            self.record_bankroll_snapshot("BET_PLACED", f"Placed bet #{bet_id} on {bet_data['match_desc']} ({bet_data['selection']} @ {bet_data['odds_taken']})")
            return bet_id

    def confirm_bet(self, bet_id: int, stake_huf: Optional[float] = None) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if stake_huf and float(stake_huf) > 0:
                cursor.execute("""
                    UPDATE virtual_bets
                    SET confirmed_by_user = 1, stake_huf = ?, potential_payout_huf = ? * odds_taken
                    WHERE id = ?
                """, (float(stake_huf), float(stake_huf), bet_id))
            else:
                cursor.execute("""
                    UPDATE virtual_bets
                    SET confirmed_by_user = 1
                    WHERE id = ?
                """, (bet_id,))

            # Also update shadow_matches if event_code is linked
            cursor.execute("SELECT event_code, match_id, stake_huf FROM virtual_bets WHERE id = ?", (bet_id,))
            brow = cursor.fetchone()
            if brow:
                st = float(stake_huf) if stake_huf else float(brow["stake_huf"] or 1500.0)
                cursor.execute("""
                    UPDATE shadow_matches 
                    SET is_placed = 1, stake_huf = ? 
                    WHERE event_code = ? OR match_id = ?
                """, (st, brow["event_code"], brow["match_id"]))

            conn.commit()
            self.record_bankroll_snapshot("BET_CONFIRMED_BY_USER", f"Feladott szelvény rögzítve a terminálon: #{bet_id}.")
            return cursor.rowcount > 0

    def get_pending_bets(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT v.*, 
                       COALESCE(v.schedule, s.schedule, m.start_time, v.placed_at) AS schedule,
                       COALESCE(v.schedule, s.schedule, m.start_time, v.placed_at) AS start_time,
                       COALESCE(v.radar_url, s.radar_url) AS radar_url,
                       COALESCE(v.betradar_id, s.betradar_id) AS betradar_id,
                       COALESCE(v.is_live, s.is_live, 0) AS is_live
                FROM virtual_bets v
                LEFT JOIN matches m ON v.match_id = m.id
                LEFT JOIN shadow_matches s ON (v.event_code = s.event_code OR v.match_id = s.match_id)
                WHERE v.status = 'PENDING'
                ORDER BY v.id DESC
            """)
            rows = [dict(row) for row in cursor.fetchall()]
            return rows

    @staticmethod
    def _parse_datetime_utc(dt_str: Optional[str]) -> Optional[datetime]:
        if not dt_str:
            return None
        s = str(dt_str).strip()
        if ' ' in s and 'T' not in s:
            s = s.replace(' ', 'T')
        if s.endswith('Z'):
            s = s[:-1] + '+00:00'
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            return None

    def get_playable_pending_bets(self, buffer_minutes: int = 5) -> List[Dict[str, Any]]:
        """
        Returns only PENDING bets for matches whose start time has NOT passed yet,
        leaving at least `buffer_minutes` for Alíz to place the slip at the counter.
        Sorts earliest kickoff first.
        """
        all_pending = self.get_pending_bets()
        now_utc = datetime.now(timezone.utc)
        min_allowed_time = now_utc + timedelta(minutes=buffer_minutes)

        playable = []
        for bet in all_pending:
            start_raw = bet.get("start_time") or bet.get("schedule")
            start_dt = self._parse_datetime_utc(start_raw)
            if start_dt is None:
                placed_dt = self._parse_datetime_utc(bet.get("placed_at"))
                if placed_dt and (now_utc - placed_dt).total_seconds() > 4 * 3600:
                    continue
                playable.append(bet)
            else:
                if start_dt > min_allowed_time:
                    playable.append(bet)

        def _get_ts(b):
            s = self._parse_datetime_utc(b.get("start_time") or b.get("schedule"))
            return s.timestamp() if s else float('inf')

        playable.sort(key=_get_ts)
        return playable

    def settle_bet(self, bet_id: int, status: str, profit_loss_huf: float, final_score: Optional[str] = None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE virtual_bets
                SET status = ?, profit_loss_huf = ?, final_score = ?, settled_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (status, profit_loss_huf, final_score, bet_id))
            conn.commit()

    def purge_unconfirmed_pending_bets(self) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM virtual_bets WHERE confirmed_by_user = 0 AND status = 'PENDING'")
            deleted = cursor.rowcount
            conn.commit()
            if deleted > 0:
                self.record_bankroll_snapshot("PURGE_UNCONFIRMED", f"Törölve {deleted} db nem megerősített automata fogadás.")
            return deleted

    def get_all_bets(self, limit: int = 200, confirmed_only: bool = True) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = """
                SELECT v.*, 
                       COALESCE(
                           v.final_score,
                           s.actual_score,
                           CASE WHEN m.score_home IS NOT NULL THEN (m.score_home || ':' || m.score_away) ELSE NULL END
                       ) AS final_score,
                       COALESCE(v.schedule, s.schedule, m.start_time, v.placed_at) AS schedule,
                       COALESCE(v.schedule, s.schedule, m.start_time, v.placed_at) AS start_time,
                       COALESCE(v.radar_url, s.radar_url) AS radar_url,
                       COALESCE(v.betradar_id, s.betradar_id) AS betradar_id,
                       COALESCE(v.is_live, s.is_live, 0) AS is_live
                FROM virtual_bets v
                LEFT JOIN matches m ON v.match_id = m.id
                LEFT JOIN shadow_matches s ON (v.event_code = s.event_code OR v.match_id = s.match_id)
            """
            if confirmed_only:
                query += " WHERE v.confirmed_by_user = 1"
            query += " ORDER BY v.id DESC LIMIT ?"
            cursor.execute(query, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    # --- Auditor Findings ---
    def record_auditor_finding(self, finding: Dict[str, Any]):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO auditor_findings (match_id, finding_type, severity, description, discrepancy_data)
                VALUES (?, ?, ?, ?, ?)
            """, (
                finding.get("match_id"),
                finding["finding_type"],
                finding["severity"],
                finding["description"],
                json.dumps(finding.get("discrepancy_data", {}), default=str)
            ))
            conn.commit()

    def get_recent_findings(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM auditor_findings ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(row) for row in cursor.fetchall()]

    # --- Learning Knowledge Base ---
    def add_knowledge_factor(self, factor: Dict[str, Any]):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO learning_knowledge_base (
                    bet_id, category, factor_name, description, itemized_points,
                    league_or_market, statistical_weight_delta
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                factor.get("bet_id"),
                factor["category"],
                factor["factor_name"],
                factor["description"],
                json.dumps(factor.get("itemized_points", []), default=str),
                factor.get("league_or_market", "GLOBAL"),
                factor.get("statistical_weight_delta", 0.0)
            ))
            conn.commit()

    def get_knowledge_base(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM learning_knowledge_base ORDER BY id DESC")
            return [dict(row) for row in cursor.fetchall()]

    def get_bankroll_history(self, limit: int = 500) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bankroll_history ORDER BY id ASC LIMIT ?", (limit,))
            rows = [dict(row) for row in cursor.fetchall()]
            current_vault = self.get_vault_profit()
            for r in rows:
                pnl = float(r.get("total_pnl_huf", 0.0))
                net_worth = config.STARTING_BANKROLL + pnl
                r["total_net_worth_huf"] = net_worth
                active = float(r.get("bankroll_huf", net_worth))
                r["active_bankroll_huf"] = active
                r["vault_profit_huf"] = max(0.0, net_worth - active)
            return rows

    # --- Shadow Matches & Full Catalog ---
    def upsert_shadow_matches(self, matches: List[Dict[str, Any]]) -> int:
        if not matches:
            return 0
        inserted_count = 0
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for m in matches:
                cursor.execute("""
                    INSERT INTO shadow_matches (
                        event_code, match_id, match_desc, sport, league, schedule,
                        odds_1, odds_x, odds_2, model_p_1, model_p_x, model_p_2,
                        vig_percent, ev_percent, status, badge_text, badge_color, rejection_summary,
                        radar_url, betradar_id, is_live
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(match_id) DO UPDATE SET
                        odds_1=excluded.odds_1,
                        odds_x=excluded.odds_x,
                        odds_2=excluded.odds_2,
                        model_p_1=excluded.model_p_1,
                        model_p_x=excluded.model_p_x,
                        model_p_2=excluded.model_p_2,
                        vig_percent=excluded.vig_percent,
                        ev_percent=excluded.ev_percent,
                        status=excluded.status,
                        badge_text=excluded.badge_text,
                        badge_color=excluded.badge_color,
                        rejection_summary=excluded.rejection_summary,
                        radar_url=excluded.radar_url,
                        betradar_id=excluded.betradar_id,
                        is_live=excluded.is_live
                """, (
                    str(m.get("event_code", "")),
                    str(m.get("match_id", m.get("id", ""))),
                    m.get("match_desc", ""),
                    m.get("sport", "football"),
                    m.get("league", ""),
                    m.get("schedule", "Péntek 20:45"),
                    float(m.get("odds_1", 1.0)),
                    float(m.get("odds_x", 0.0)),
                    float(m.get("odds_2", 1.0)),
                    float(m.get("model_p_1", 0.0)),
                    float(m.get("model_p_x", 0.0)),
                    float(m.get("model_p_2", 0.0)),
                    float(m.get("vig_percent", 8.0)),
                    float(m.get("ev_percent", 0.0)),
                    m.get("status", "REJECTED"),
                    m.get("badge_text", "❌ ELVETVE"),
                    m.get("badge_color", "rose"),
                    m.get("rejection_summary", ""),
                    m.get("radar_url", None),
                    m.get("betradar_id", None),
                    int(m.get("is_live", 0))
                ))
                inserted_count += 1
            conn.commit()
        return inserted_count

    def get_shadow_matches(self, sport: str = "all", search: str = "", limit: Optional[int] = None, date_prefix: str = "") -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM shadow_matches WHERE LENGTH(event_code) >= 5"
            params = []
            if sport and sport.lower() != "all":
                query += " AND LOWER(sport) = ?"
                params.append(sport.lower())
            if date_prefix:
                query += " AND schedule LIKE ?"
                params.append(f"{date_prefix}%")
            if search:
                query += " AND (LOWER(match_desc) LIKE ? OR LOWER(league) LIKE ? OR event_code LIKE ?)"
                search_param = f"%{search.lower()}%"
                params.extend([search_param, search_param, search_param])
            query += " ORDER BY CASE WHEN status LIKE 'SELECTED%' THEN 0 ELSE 1 END, ev_percent DESC"
            if limit is not None and limit > 0:
                query += " LIMIT ?"
                params.append(limit)
            cursor.execute(query, tuple(params))
            return [dict(row) for row in cursor.fetchall()]

    def count_shadow_matches(self) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM shadow_matches WHERE LENGTH(event_code) >= 5")
            row = cursor.fetchone()
            return row[0] if row else 0

    def get_shadow_matches_counts(self, today_prefix: str = "") -> Dict[str, int]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM shadow_matches WHERE LENGTH(event_code) >= 5")
            total = cursor.fetchone()[0]
            today_count = 0
            if today_prefix:
                cursor.execute("SELECT COUNT(*) FROM shadow_matches WHERE LENGTH(event_code) >= 5 AND schedule LIKE ?", (f"{today_prefix}%",))
                today_count = cursor.fetchone()[0]
            return {"total": total, "today": today_count}

    # --- Relational Match Recommendations & Placements ---
    def get_recommended_matches(self, package_type: str = "daily") -> List[Dict[str, Any]]:
        """
        Relational query for active AI-recommended matches directly from the database.
        Zero dictionary re-packaging, returns complete schema with radar_url and schedule.
        """
        default_stake = 300.0 if package_type == "weekly" else 1500.0
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc + timedelta(hours=2) # Budapest CET/CEST
        min_allowed_time = (now_local + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.*,
                       COALESCE(s.recommended_odds, CASE WHEN s.odds_1 <= s.odds_2 THEN s.odds_1 ELSE s.odds_2 END) AS odds_taken,
                       COALESCE(s.recommended_selection, CASE WHEN s.odds_1 <= s.odds_2 THEN '1' ELSE '2' END) AS selection,
                       '1X2' AS bet_market,
                       COALESCE(v.stake_huf, s.stake_huf, ?) AS stake_huf,
                       ROUND(COALESCE(v.stake_huf, s.stake_huf, ?) * COALESCE(s.recommended_odds, CASE WHEN s.odds_1 <= s.odds_2 THEN s.odds_1 ELSE s.odds_2 END)) AS potential_payout_huf,
                       COALESCE(s.rejection_summary, 'Valós +EV értékfogadás a Szerencsejáték Zrt. kínálatából.') AS rationale,
                       COALESCE(v.confirmed_by_user, s.is_placed, 0) AS confirmed_by_user,
                       v.id AS bet_id
                FROM shadow_matches s
                LEFT JOIN virtual_bets v ON (s.event_code = v.event_code AND v.status = 'PENDING')
                WHERE s.is_recommended = 1 
                  AND s.package_type = ?
                  AND (s.schedule IS NULL OR s.schedule >= ?)
                ORDER BY s.ev_percent DESC, s.vig_percent ASC
            """, (default_stake, default_stake, package_type, min_allowed_time))
            rows = [dict(row) for row in cursor.fetchall()]
            for r in rows:
                if not r.get("stake_huf"):
                    r["stake_huf"] = default_stake
                r["stake_huf"] = float(r["stake_huf"])
                if not r.get("odds_taken"):
                    r["odds_taken"] = float(r.get("odds_1") or 1.5)
                r["odds_taken"] = float(r["odds_taken"])
                if not r.get("potential_payout_huf"):
                    r["potential_payout_huf"] = round(r["stake_huf"] * r["odds_taken"])
                r["potential_payout_huf"] = round(float(r["potential_payout_huf"]))
            return rows

    def refresh_recommended_matches(self, package_type: str = "daily", limit: int = 4) -> List[Dict[str, Any]]:
        """
        Database-driven selection of top upcoming +EV matches with official 5-digit event codes.
        Marks them as is_recommended = 1 in the database.
        """
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc + timedelta(hours=2) # Budapest CET/CEST
        now_str = now_local.strftime("%Y-%m-%d %H:%M")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Reset current recommendations for this package type if matches already started
            cursor.execute("""
                UPDATE shadow_matches 
                SET is_recommended = 0 
                WHERE package_type = ? AND (schedule IS NOT NULL AND schedule < ?)
            """, (package_type, now_str[:16]))
            
            # Check how many active valid future recommendations we currently have
            cursor.execute("""
                SELECT COUNT(*) FROM shadow_matches 
                WHERE is_recommended = 1 AND package_type = ? AND (schedule IS NULL OR schedule >= ?)
            """, (package_type, now_str[:16]))
            active_count = cursor.fetchone()[0]

            if active_count < limit:
                # Clear all previous recommendations for this package to set fresh slate
                cursor.execute("UPDATE shadow_matches SET is_recommended = 0 WHERE package_type = ?", (package_type,))
                
                # Pure SQL selection of top upcoming matches:
                # - 5-digit event_code
                # - future schedule
                # - reasonable odds (1.20 - 3.50)
                # - lowest vig and highest EV
                cursor.execute("""
                    SELECT match_id, odds_1, odds_2, ev_percent 
                    FROM shadow_matches
                    WHERE LENGTH(event_code) = 5
                      AND schedule IS NOT NULL 
                      AND schedule >= ?
                      AND MIN(odds_1, odds_2) >= 1.20 
                      AND MIN(odds_1, odds_2) <= 3.50
                    ORDER BY vig_percent ASC, ev_percent DESC
                    LIMIT ?
                """, (now_str[:16], limit))
                candidates = cursor.fetchall()
                
                for row in candidates:
                    m_id = row["match_id"]
                    o1 = row["odds_1"]
                    o2 = row["odds_2"]
                    sel = "1" if o1 <= o2 else "2"
                    ch_odds = o1 if o1 <= o2 else o2
                    cursor.execute("""
                        UPDATE shadow_matches
                        SET is_recommended = 1,
                            package_type = ?,
                            recommended_selection = ?,
                            recommended_odds = ?
                        WHERE match_id = ?
                    """, (package_type, sel, ch_odds, m_id))
                conn.commit()

        return self.get_recommended_matches(package_type=package_type)

    def confirm_bet_by_event_code(self, event_code: str, stake_huf: float = 1500.0) -> Optional[int]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # 1. Update shadow_matches flag
            cursor.execute("""
                UPDATE shadow_matches 
                SET is_placed = 1, stake_huf = ? 
                WHERE event_code = ? OR match_id = ?
            """, (stake_huf, str(event_code), f"SZ_{event_code}"))
            
            # 2. Check if already exists in virtual_bets
            cursor.execute("SELECT id FROM virtual_bets WHERE event_code = ? OR match_id = ?", (str(event_code), f"SZ_{event_code}"))
            existing = cursor.fetchone()
            if existing:
                bet_id = existing["id"]
                cursor.execute("""
                    UPDATE virtual_bets
                    SET confirmed_by_user = 1, stake_huf = ?, potential_payout_huf = ? * odds_taken
                    WHERE id = ?
                """, (float(stake_huf), float(stake_huf), bet_id))
                conn.commit()
                self.record_bankroll_snapshot("BET_CONFIRMED_BY_USER", f"Feladott szelvény rögzítve a terminálon: #{bet_id}.")
                return bet_id
            
            # 3. If not in virtual_bets, copy full record from shadow_matches
            cursor.execute("SELECT * FROM shadow_matches WHERE event_code = ? OR match_id = ? LIMIT 1", (str(event_code), f"SZ_{event_code}"))
            match_row = cursor.fetchone()
            if match_row:
                m = dict(match_row)
                sel = m.get("recommended_selection") or ("1" if m.get("odds_1", 1.0) <= m.get("odds_2", 99.0) else "2")
                odds = m.get("recommended_odds") or (m.get("odds_1") if sel == "1" else m.get("odds_2", 1.5))
                cursor.execute("""
                    INSERT INTO virtual_bets (
                        match_id, event_code, match_desc, sport, league, schedule, bet_market, selection,
                        odds_taken, model_probability, market_vig_free_prob, ev_percentage,
                        stake_huf, potential_payout_huf, status, rationale, math_reasoning, risk_mode,
                        confirmed_by_user, radar_url, betradar_id, is_live
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?)
                """, (
                    m.get("match_id", f"SZ_{event_code}"),
                    str(event_code),
                    m.get("match_desc", ""),
                    m.get("sport", "football"),
                    m.get("league", ""),
                    m.get("schedule", ""),
                    "1X2",
                    sel,
                    float(odds),
                    float(m.get("model_p_1", 0.5)),
                    round(1.0 / (1.0 + m.get("vig_percent", 6.0)/100.0), 2),
                    float(m.get("ev_percent", 5.0)),
                    float(stake_huf),
                    round(float(stake_huf) * float(odds)),
                    m.get("rejection_summary") or "Valós +EV értékfogadás a Szerencsejáték Zrt. kínálatából.",
                    "Lottózói terminálon feladott éles szelvény.",
                    "auto",
                    1,
                    m.get("radar_url"),
                    m.get("betradar_id"),
                    int(m.get("is_live", 0))
                ))
                new_id = cursor.lastrowid
                conn.commit()
                self.record_bankroll_snapshot("BET_PLACED", f"Placed bet #{new_id} on {m.get('match_desc', '')}")
                self.record_bankroll_snapshot("BET_CONFIRMED_BY_USER", f"Feladott szelvény rögzítve a terminálon: #{new_id}.")
                return new_id
        return None

    # =========================================================================
    # V-SPORT AUTONOMOUS TRACKING & AUDITING OPERATIONS
    # =========================================================================
    def record_vsport_bet(
        self,
        arena_id: str,
        round_nr: int,
        channel_id: int,
        event_code: str,
        match_id: int,
        match_desc: str,
        home_team: str,
        away_team: str,
        home_club_id: int,
        away_club_id: int,
        market_code: str,
        market_name: str,
        selection: str,
        odds: float,
        model_prob: float,
        confidence_desc: str,
        stake_huf: float = 1500.0,
        start_ts: int = 0,
        end_ts: int = 0
    ) -> Optional[int]:
        """Atomically records a recommended V-Sport bet. Skips duplicates via match_id + market_code."""
        potential_payout = round(float(stake_huf) * float(odds), 2)
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO vsport_bets (
                    arena_id, round_nr, channel_id, event_code, match_id,
                    match_desc, home_team, away_team, home_club_id, away_club_id,
                    market_code, market_name, selection, odds, model_prob,
                    confidence_desc, stake_huf, potential_payout_huf, status,
                    start_ts, end_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
            """, (
                arena_id, round_nr, channel_id, event_code, match_id,
                match_desc, home_team, away_team, home_club_id, away_club_id,
                market_code, market_name, selection, float(odds), float(model_prob),
                confidence_desc, float(stake_huf), potential_payout,
                start_ts, end_ts
            ))
            conn.commit()
            return cursor.lastrowid if cursor.rowcount > 0 else None

    def get_pending_vsport_bets(self, max_end_ts: Optional[int] = None) -> List[Dict[str, Any]]:
        """Returns all PENDING V-Sport bets, optionally filtered by end_ts <= max_end_ts."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if max_end_ts:
                cursor.execute("""
                    SELECT * FROM vsport_bets 
                    WHERE status = 'PENDING' AND end_ts <= ?
                    ORDER BY end_ts ASC
                """, (max_end_ts,))
            else:
                cursor.execute("""
                    SELECT * FROM vsport_bets 
                    WHERE status = 'PENDING'
                    ORDER BY id ASC
                """)
            return [dict(row) for row in cursor.fetchall()]

    def settle_vsport_bet(self, bet_id: int, status: str, profit_loss_huf: float, final_score: str) -> bool:
        """Settles a V-Sport bet with its final score, outcome status, and net PnL."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            now_iso = datetime.now(timezone.utc).isoformat()
            cursor.execute("""
                UPDATE vsport_bets
                SET status = ?, profit_loss_huf = ?, final_score = ?, settled_at = ?
                WHERE id = ?
            """, (status, float(profit_loss_huf), final_score, now_iso, bet_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_vsport_history(self, limit: int = 50, arena_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetches recent V-Sport bets for audit displays and transparency scoreboards."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if arena_id:
                cursor.execute("""
                    SELECT * FROM vsport_bets 
                    WHERE arena_id = ?
                    ORDER BY id DESC LIMIT ?
                """, (arena_id, limit))
            else:
                cursor.execute("""
                    SELECT * FROM vsport_bets 
                    ORDER BY id DESC LIMIT ?
                """, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def get_vsport_performance_stats(self, arena_id: Optional[str] = None) -> Dict[str, Any]:
        """Calculates win rate, total stakes, PnL, and ROI for all settled V-Sport bets."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            where_clause = "WHERE arena_id = ?" if arena_id else ""
            params = (arena_id,) if arena_id else ()

            cursor.execute(f"""
                SELECT 
                    COUNT(*) as total_count,
                    SUM(CASE WHEN status = 'WON' THEN 1 ELSE 0 END) as won_count,
                    SUM(CASE WHEN status = 'LOST' THEN 1 ELSE 0 END) as lost_count,
                    SUM(CASE WHEN status = 'VOID' THEN 1 ELSE 0 END) as void_count,
                    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END) as pending_count,
                    COALESCE(SUM(CASE WHEN status IN ('WON', 'LOST', 'VOID') THEN stake_huf ELSE 0 END), 0.0) as total_settled_stake,
                    COALESCE(SUM(CASE WHEN status IN ('WON', 'LOST', 'VOID') THEN profit_loss_huf ELSE 0 END), 0.0) as total_pnl
                FROM vsport_bets
                {where_clause}
            """, params)
            row = cursor.fetchone()
            if not row:
                return {
                    "total_count": 0, "won_count": 0, "lost_count": 0, "void_count": 0, "pending_count": 0,
                    "win_rate_pct": 0.0, "total_settled_stake": 0.0, "total_pnl": 0.0, "roi_pct": 0.0
                }

            r = dict(row)
            won = r.get("won_count") or 0
            lost = r.get("lost_count") or 0
            void_c = r.get("void_count") or 0
            decisive = won + lost
            win_rate = round((won / decisive * 100.0), 1) if decisive > 0 else 0.0
            staked = r.get("total_settled_stake") or 0.0
            pnl = r.get("total_pnl") or 0.0
            roi = round((pnl / staked * 100.0), 2) if staked > 0 else 0.0

            return {
                "total_count": r.get("total_count", 0),
                "won_count": won,
                "lost_count": lost,
                "void_count": void_c,
                "pending_count": r.get("pending_count", 0),
                "decisive_count": decisive,
                "win_rate_pct": win_rate,
                "total_settled_stake": round(staked, 2),
                "total_pnl": round(pnl, 2),
                "roi_pct": roi
            }

    def record_lotto_winner(
        self,
        game_type: str,
        draw_date: str,
        package_name: str,
        ticket_id: int,
        played_main: List[int],
        played_euro: List[int],
        drawn_main: List[int],
        drawn_euro: List[int],
        hits_main: int,
        hits_euro: int,
        hit_numbers_main: List[int],
        hit_numbers_euro: List[int],
        tier_category: str,
        tier_name: str,
        payout_ft: str,
        payout_amount: float = 0.0,
        draw_week: str = "",
        draw_text: str = "",
        learning_features: Optional[Dict[str, Any]] = None
    ) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO lotto_winning_history (
                    game_type, draw_date, draw_week, draw_text,
                    package_name, ticket_id,
                    played_main, played_euro,
                    drawn_main, drawn_euro,
                    hits_main, hits_euro,
                    hit_numbers_main, hit_numbers_euro,
                    tier_category, tier_name,
                    payout_ft, payout_amount,
                    learning_features
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_type, draw_date, package_name, ticket_id) 
                DO UPDATE SET 
                    payout_ft = excluded.payout_ft,
                    payout_amount = excluded.payout_amount,
                    learning_features = excluded.learning_features
            """, (
                game_type,
                draw_date,
                draw_week,
                draw_text,
                package_name,
                ticket_id,
                json.dumps(played_main),
                json.dumps(played_euro),
                json.dumps(drawn_main),
                json.dumps(drawn_euro),
                hits_main,
                hits_euro,
                json.dumps(hit_numbers_main),
                json.dumps(hit_numbers_euro),
                tier_category,
                tier_name,
                payout_ft,
                payout_amount,
                json.dumps(learning_features or {})
            ))
            conn.commit()
            return cursor.lastrowid

    def get_lotto_winners(self, game_type: str = "Eurojackpot") -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM lotto_winning_history
                WHERE game_type = ?
                ORDER BY draw_date DESC, id DESC
            """, (game_type,))
            rows = cursor.fetchall()
            results = []
            for r in rows:
                d = dict(r)
                d["played_main"] = json.loads(d["played_main"]) if d.get("played_main") else []
                d["played_euro"] = json.loads(d["played_euro"]) if d.get("played_euro") else []
                d["drawn_main"] = json.loads(d["drawn_main"]) if d.get("drawn_main") else []
                d["drawn_euro"] = json.loads(d["drawn_euro"]) if d.get("drawn_euro") else []
                d["hit_numbers_main"] = json.loads(d["hit_numbers_main"]) if d.get("hit_numbers_main") else []
                d["hit_numbers_euro"] = json.loads(d["hit_numbers_euro"]) if d.get("hit_numbers_euro") else []
                d["learning_features"] = json.loads(d["learning_features"]) if d.get("learning_features") else {}
                results.append(d)
            return results

db = DatabaseManager()
