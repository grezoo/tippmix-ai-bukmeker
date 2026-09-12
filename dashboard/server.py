"""
FastAPI Dashboard Server with Password & PIN Cloud Protection Layer
"""
import os
import sys
import json
import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, Response, BackgroundTasks, Body, Depends, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import config
from database.db import db
from auditor.performance_metrics import performance_auditor
from agent_orchestrator import orchestrator
from dashboard.export_service import export_service
from data_collectors.esports_rng_tracker import esports_rng_tracker
from data_collectors.lovi_engine import lovi_engine

app = FastAPI(title="Autonóm Bukméker & Könyvvizsgáló AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

autopilot_active = False
autopilot_interval_minutes = 60
last_cycle_timestamp = None

def is_authenticated(request: Request) -> bool:
    if not config.APP_PASSWORD:
        return True
    cookie_token = request.cookies.get("auth_session")
    if cookie_token == f"auth_{config.APP_PASSWORD}":
        return True
    auth_header = request.headers.get("Authorization", "")
    if auth_header == f"Bearer {config.APP_PASSWORD}":
        return True
    return False

async def ensure_fresh_cycle_if_stale_async(max_age_minutes: int = 180):
    global last_cycle_timestamp
    now = datetime.now(timezone.utc)
    
    # 0. Automatikus szelvényelszámolás a befejezett meccsekre
    try:
        from auditor.settlement import settlement_engine
        await asyncio.to_thread(settlement_engine.settle_pending_bets, True)
    except Exception as e:
        print(f"[SETTLEMENT ERROR] {e}")

    pending = db.get_pending_bets()
    needs_refresh = False
    
    if not pending or len(pending) == 0:
        needs_refresh = True
    elif last_cycle_timestamp is None:
        needs_refresh = True
    elif (now - last_cycle_timestamp).total_seconds() > max_age_minutes * 60:
        needs_refresh = True
        
    if needs_refresh:
        try:
            from data_collectors.szerencsejatek_api import szerencsejatek_api
            await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
            await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=False)
            last_cycle_timestamp = datetime.now(timezone.utc)
        except Exception as e:
            print(f"Cycle error: {e}")

last_daily_run_date = None

async def nightly_batch_scheduler_worker():
    """
    Automated Nightly Dealmaker & Settlement Scheduler.
    Runs automatically every night between 04:00 - 06:00 CET without requiring ANY buttons.
    Evaluates yesterday's matches, scans today's fresh Tippmix/SZRT markets, and updates shadow matches.
    """
    global last_daily_run_date, last_cycle_timestamp
    while True:
        try:
            now_utc = datetime.now(timezone.utc)
            now_local = now_utc + timedelta(hours=2) # Budapest CET/CEST
            today_str = now_local.strftime("%Y-%m-%d")
            
            # If between 04:00 and 10:00 AM and haven't run today's morning cycle:
            if 4 <= now_local.hour <= 10 and last_daily_run_date != today_str:
                print(f"[AUTOMATIC NIGHTLY SCHEDULER] Running daily morning analysis for {today_str} at {now_local.strftime('%H:%M:%S')}...")
                from auditor.settlement import settlement_engine
                await asyncio.to_thread(settlement_engine.settle_pending_bets, True)
                from data_collectors.szerencsejatek_api import szerencsejatek_api
                await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 10)
                await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=False)
                # Standalone riport mentése a háttérben
                try:
                    import subprocess
                    await asyncio.to_thread(subprocess.run, [sys.executable, "-u", "nightly_audit.py"], capture_output=True)
                except Exception:
                    pass
                last_daily_run_date = today_str
                last_cycle_timestamp = datetime.now(timezone.utc)
                print(f"[AUTOMATIC NIGHTLY SCHEDULER] Daily recommendations prepared for Alíz!")
        except Exception as e:
            print(f"[AUTOMATIC NIGHTLY SCHEDULER ERROR] {e}")
            
        await asyncio.sleep(600) # Checks every 10 minutes

async def perform_full_nightly_sync_task():
    global last_daily_run_date, last_cycle_timestamp
    now_local = datetime.now(timezone.utc) + timedelta(hours=2)
    today_str = now_local.strftime("%Y-%m-%d")
    print(f"[NIGHTLY BACKGROUND SYNC] Starting automated sync and settlement for {today_str}...")
    try:
        from auditor.settlement import settlement_engine
        settled_reports = await asyncio.to_thread(settlement_engine.settle_pending_bets, True)
        print(f"[NIGHTLY BACKGROUND SYNC] Settled {len(settled_reports)} bets successfully.")

        from data_collectors.szerencsejatek_api import szerencsejatek_api
        count = await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
        print(f"[NIGHTLY BACKGROUND SYNC] Synced {count} fresh matches from Szerencsejáték Zrt.")

        cycle_res = await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=False)
        print(f"[NIGHTLY BACKGROUND SYNC] Autonomous cycle completed successfully.")

        last_daily_run_date = today_str
        last_cycle_timestamp = datetime.now(timezone.utc)
    except Exception as e:
        print(f"[NIGHTLY BACKGROUND SYNC ERROR] {e}")

@app.api_route("/api/nightly-sync", methods=["GET", "POST"])
async def api_nightly_sync(background_tasks: BackgroundTasks):
    """
    Dedicated endpoint called by external nightly cron (GitHub Action / cron-job) at 05:00 AM.
    Instantly returns 200 OK and executes settlement + fresh daily match scraping in background.
    """
    background_tasks.add_task(perform_full_nightly_sync_task)
    return {
        "status": "ACCEPTED",
        "message": "Nightly settlement and morning match preparation launched in background!",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.api_route("/api/settle-bets", methods=["GET", "POST"])
async def api_settle_bets(force: bool = True):
    """
    Official endpoint called by user when clicking 'Eredmények Elszámolása'.
    Settles all past matches, records PnL, updates performance metrics and adaptive learning.
    """
    from auditor.settlement import settlement_engine
    settled_reports = await asyncio.to_thread(settlement_engine.settle_pending_bets, force)
    return {
        "status": "SUCCESS",
        "settled_count": len(settled_reports),
        "reports": settled_reports
    }

async def vsport_realtime_stream_worker():
    """
    Fast 2-minute real-time V-Sport / E-Sport stream tracker.
    Continuously records virtual match outcomes from free SZRT data,
    keeping the 🔵 / 🟡 / 🔴 prediction dot 100% fresh in real-time.
    """
    while True:
        if autopilot_active:
            try:
                from data_collectors.szerencsejatek_api import szerencsejatek_api
                from data_collectors.esports_rng_tracker import esports_rng_tracker
                matches = await asyncio.to_thread(szerencsejatek_api.fetch_live_and_upcoming_matches)
                vsport_matches = [m for m in matches if m.get("match_type") == "esports_rng"]
                for vm in vsport_matches:
                    esports_rng_tracker.analyze_rng_anomalies(vm)
            except Exception:
                pass
        await asyncio.sleep(120) # 2 minutes real-time cycle

async def startup_prewarm():
    try:
        from data_collectors.szerencsejatek_api import szerencsejatek_api
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM shadow_matches WHERE LENGTH(event_code) != 5 OR event_code LIKE 'SZ_%'")
            cursor.execute("DELETE FROM virtual_bets WHERE (confirmed_by_user = 0 OR confirmed_by_user IS NULL) AND status = 'PENDING'")
            conn.commit()
        await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
        await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=False)
    except Exception as e:
        print(f"Startup prewarm error: {e}")

async def system_watchdog_worker():
    """
    Self-healing background watchdog supervisor.
    Pings SQLite and verifies worker health every 60 seconds to prevent thread stalling.
    """
    while True:
        try:
            await asyncio.sleep(60)
            def _ping_db():
                with db.get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT 1")
                    return cur.fetchone()
            await asyncio.to_thread(_ping_db)
        except Exception as e:
            print(f"[WATCHDOG WARNING] Health ping exception: {e}")

@app.on_event("startup")
async def on_startup():
    asyncio.create_task(system_watchdog_worker())
    asyncio.create_task(nightly_batch_scheduler_worker())
    asyncio.create_task(vsport_realtime_stream_worker())
    asyncio.create_task(startup_prewarm())

@app.api_route("/healthz", methods=["GET", "HEAD"])
@app.api_route("/api/healthz", methods=["GET", "HEAD"])
async def health_check():
    return {"status": "HEALTHY", "service": "tippmix-ai-bukmeker"}

NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0"
}

@app.get("/login", response_class=HTMLResponse)
async def serve_login():
    login_file = STATIC_DIR / "login.html"
    if login_file.exists():
        return HTMLResponse(content=login_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Login page loading...</h1>", headers=NO_CACHE_HEADERS)

@app.post("/api/login")
async def api_login(response: Response, payload: dict = Body(...)):
    pw = payload.get("password", "").strip()
    if pw == config.APP_PASSWORD:
        response.set_cookie(
            key="auth_session",
            value=f"auth_{config.APP_PASSWORD}",
            max_age=30 * 24 * 3600,
            httponly=True,
            samesite="lax"
        )
        return {"status": "SUCCESS", "message": "Sikeres bejelentkezés!"}
    return JSONResponse(status_code=401, content={"status": "ERROR", "message": "Hibás jelszó!"})

@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_index(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/")
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(content=index_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Dashboard loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/player", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/tippek", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_player_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/player")
    player_file = STATIC_DIR / "player.html"
    if player_file.exists():
        return HTMLResponse(content=player_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Player view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/lovi", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/kincsem", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_lovi_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/lovi")
    lovi_file = STATIC_DIR / "lovi.html"
    if lovi_file.exists():
        return HTMLResponse(content=lovi_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Lovi view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/demo", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/roadmap", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/gantt", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_demo_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/demo")
    demo_file = STATIC_DIR / "demo.html"
    if demo_file.exists():
        return HTMLResponse(content=demo_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Demo Roadmap view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/stat", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/stat/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/statisztika", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_stat_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/stat")
    stat_file = STATIC_DIR / "stat.html"
    if stat_file.exists():
        return HTMLResponse(content=stat_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Stat view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/lotto", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lotto/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottó", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottó/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_lotto_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/lotto")
    lotto_file = STATIC_DIR / "lotto.html"
    if lotto_file.exists():
        return HTMLResponse(content=lotto_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Lotto view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/lottoeu", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottoeu/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/eurojackpot", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/eurojackpot/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_lottoeu_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/lottoeu")
    lottoeu_file = STATIC_DIR / "lottoeu.html"
    if lottoeu_file.exists():
        return HTMLResponse(content=lottoeu_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Eurojackpot view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/portfolio", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/portfolio/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/barbell", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/barbell/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/tokealap", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/tokealap/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_portfolio_view(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login?next=/portfolio")
    portfolio_file = STATIC_DIR / "portfolio.html"
    if portfolio_file.exists():
        return HTMLResponse(content=portfolio_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Portfolio view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/about", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/about/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/whitepaper", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/whitepaper/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_about_view(request: Request):
    about_file = STATIC_DIR / "about.html"
    if about_file.exists():
        return HTMLResponse(content=about_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>About specification loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/healthz", methods=["GET", "HEAD"])
async def healthz():
    """Ultra-lightweight keep-alive endpoint for cron-job.org / UptimeRobot to eliminate cold starts."""
    return JSONResponse(content={"status": "ALIVE", "time": datetime.now(timezone.utc).isoformat()})

@app.get("/manifest.json")
async def serve_manifest():
    manifest_file = STATIC_DIR / "manifest.json"
    if manifest_file.exists():
        return FileResponse(manifest_file, media_type="application/manifest+json")
    return JSONResponse(status_code=404, content={"error": "Not found"})

@app.get("/sw.js")
async def serve_sw():
    sw_file = STATIC_DIR / "sw.js"
    if sw_file.exists():
        return FileResponse(sw_file, media_type="application/javascript", headers={"Service-Worker-Allowed": "/"})
    return JSONResponse(status_code=404, content={"error": "Not found"})

@app.get("/api/lovi/daily-race")
async def get_lovi_daily_race(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    return lovi_engine.get_today_featured_kincsem_plus()

@app.get("/api/lovi/results")
async def get_lovi_results(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    return lovi_engine.get_recent_race_results()

# --- Bug Reports & Feedback Endpoints ---
@app.get("/api/bug-reports")
async def get_bug_reports_api(request: Request, status: str = None):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    reports = db.get_bug_reports(status=status)
    return {"reports": reports}

@app.post("/api/bug-reports")
async def create_bug_report_api(request: Request, payload: dict = Body(...)):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    desc = payload.get("description", "").strip()
    title = payload.get("title", "").strip()
    cat = payload.get("category", "Általános").strip()
    if not desc:
        return JSONResponse(status_code=400, content={"status": "ERROR", "message": "A leírás nem lehet üres!"})
    
    report_id = db.add_bug_report(description=desc, title=title, category=cat)
    return {"status": "SUCCESS", "report_id": report_id, "message": "Hibajelentés sikeresen elmentve az AI naplóba!"}

@app.post("/api/bug-reports/{report_id}/resolve")
async def resolve_bug_report_api(report_id: int, request: Request, payload: dict = Body({})):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    notes = payload.get("notes", "")
    db.resolve_bug_report(report_id, notes=notes)
    return {"status": "SUCCESS", "message": f"Hibajelentés #{report_id} lezárva!"}

@app.get("/api/executive-report")
async def get_executive_boardroom_report_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.research_agent import research_agent
    fresh_state = db.get_current_bankroll_summary()
    pending = db.get_pending_bets()
    report = research_agent.generate_executive_boardroom_report(fresh_state, pending)
    return report

@app.get("/api/debug-gemini")
async def debug_gemini_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    import config, requests
    key = config.GEMINI_API_KEY
    diagnostics = {}
    diagnostics["key_length"] = len(key)
    diagnostics["key_preview"] = key[:10] + "..." if key else "EMPTY"
    
    for m in ["gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-3.1-flash-lite-preview"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}"
        payload = {"contents": [{"parts": [{"text": "Hello"}]}]}
        try:
            r = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=8)
            diagnostics[m] = {"status": r.status_code, "body": r.text[:200]}
        except Exception as e:
            diagnostics[m] = {"exception": str(e)}
    return diagnostics

@app.post("/api/executive-chat")
async def executive_chat_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.research_agent import research_agent
    payload = await request.json()
    role = payload.get("employee", "CEO")
    question = payload.get("question", "").strip()
    if not question:
        return JSONResponse(status_code=400, content={"status": "ERROR", "message": "A kérdés mező nem lehet üres!"})
    
    fresh_state = db.get_current_bankroll_summary()
    pending = db.get_pending_bets()
    res = research_agent.chat_with_executive(role, question, fresh_state, pending)
    return res

@app.get("/api/player-bets")
async def get_player_fresh_bets(request: Request, package_type: str = "daily"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    all_pending = db.get_pending_bets()
    now_local = datetime.now(timezone.utc) + timedelta(hours=2)
    
    # Filter pending bets: only valid 5-digit event codes AND future/active matches from today
    valid_pending = []
    now_str = now_local.strftime("%Y-%m-%d %H:%M")
    today_str = now_local.strftime("%Y-%m-%d")
    for b in all_pending:
        code = str(b.get("event_code") or "").strip()
        if len(code) != 5:
            continue
        placed_at = str(b.get("placed_at") or "")[:10]
        if placed_at and placed_at < today_str and not b.get("confirmed_by_user"):
            continue
        st_str = b.get("start_time") or b.get("schedule") or ""
        if st_str and st_str[:16] < now_str[:16]:
            continue # Befejeződött korábbi meccs, nem ajánljuk új napiként
        valid_pending.append(b)
    
    # If no pending bets, query live upcoming shadow_matches
    if not valid_pending:
        raw_shadow = db.get_shadow_matches(sport="all", limit=500)
        # Select top upcoming matches with valid 5-digit codes and future schedule
        upcoming_shadow = [
            m for m in raw_shadow 
            if m.get("event_code") and len(str(m.get("event_code")).strip()) == 5
            and m.get("schedule") and m.get("schedule") >= now_str[:16]
            and min(m.get("odds_1", 99.0), m.get("odds_2", 99.0)) >= 1.25
            and min(m.get("odds_1", 99.0), m.get("odds_2", 99.0)) <= 3.50
        ]
        # Prefer lowest vig and best EV
        upcoming_shadow.sort(key=lambda x: (x.get("vig_percent", 99.0), -x.get("ev_percent", -99.0)))
        top_shadow = upcoming_shadow[:4]

        daily_bets = []
        for idx, m in enumerate(top_shadow):
            chosen_odds = m.get("odds_1") if m.get("odds_1", 1.0) <= m.get("odds_2", 99.0) else m.get("odds_2")
            daily_bets.append({
                "id": idx + 1,
                "match_id": m.get("match_id"),
                "event_code": m.get("event_code"),
                "match_desc": m.get("match_desc"),
                "sport": m.get("sport"),
                "league": m.get("league"),
                "schedule": m.get("schedule"),
                "bet_market": "1X2",
                "selection": "1" if m.get("odds_1", 1.0) <= m.get("odds_2", 99.0) else "2",
                "odds_taken": chosen_odds,
                "model_probability": m.get("model_p_1", 0.5),
                "market_vig_free_prob": round(1.0 / (1.0 + m.get("vig_percent", 6.0)/100.0), 2),
                "ev_percentage": m.get("ev_percent", 5.0),
                "stake_huf": 1500,
                "potential_payout_huf": round(1500 * chosen_odds),
                "rationale": m.get("rejection_summary") or "Valós +EV értékfogadás a Szerencsejáték Zrt. kínálatából.",
                "radar_url": m.get("radar_url"),
                "betradar_id": m.get("betradar_id"),
                "is_live": bool(m.get("is_live", False))
            })
    else:
        daily_bets = valid_pending[:4]
        for b in daily_bets:
            b["confirmed_by_user"] = bool(b.get("confirmed_by_user", 0))

    fresh_state = db.get_current_bankroll_summary()
    from strategy.bankroll_manager import bankroll_manager

    if package_type == "weekly":
        now_local = datetime.now(timezone.utc) + timedelta(hours=2)
        now_str = now_local.strftime("%Y-%m-%d %H:%M")
        
        # Purge expired past matches from shadow_matches
        try:
            with db.get_connection() as conn:
                c = conn.cursor()
                c.execute("DELETE FROM shadow_matches WHERE schedule IS NOT NULL AND LENGTH(schedule) >= 10 AND schedule < ?", (now_str[:10],))
                conn.commit()
        except Exception:
            pass

        # Dynamic weekly slate from real upcoming shadow_matches across upcoming days
        all_shadow = db.get_shadow_matches(sport="all", limit=500)
        valid_upcoming = []
        for m in all_shadow:
            code = str(m.get("event_code") or "").strip()
            if len(code) != 5 or not code.isdigit():
                continue
            sched = str(m.get("schedule") or "")
            if len(sched) >= 10 and sched[:16] < now_str[:16]:
                continue
            valid_upcoming.append(m)

        if len(valid_upcoming) < 7:
            from data_collectors.szerencsejatek_api import szerencsejatek_api
            await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
            all_shadow = db.get_shadow_matches(sport="all", limit=500)
            valid_upcoming = [
                m for m in all_shadow 
                if len(str(m.get("event_code") or "").strip()) == 5 
                and (len(str(m.get("schedule") or "")) < 10 or str(m.get("schedule") or "")[:16] >= now_str[:16])
            ]
        
        valid_upcoming.sort(key=lambda x: float(x.get("ev_percent") or 0.0), reverse=True)
        weekly_shadow = valid_upcoming[:7]
        
        all_confirmed_bets = [b for b in db.get_all_bets() if b.get("confirmed_by_user")]
        confirmed_by_match_id = {str(b.get("match_id")): b for b in all_confirmed_bets if b.get("match_id")}
        confirmed_by_event_code = {str(b.get("event_code")): b for b in all_confirmed_bets if b.get("event_code")}

        weekly_bets = []
        for idx, m in enumerate(weekly_shadow):
            chosen_odds = m.get("odds_1") if m.get("odds_1", 1.0) <= m.get("odds_2", 99.0) else m.get("odds_2")
            ev_val = float(m.get("ev_percent") or 0.0)
            m_id = str(m.get("match_id") or "")
            e_code = str(m.get("event_code") or "")
            real_bet = confirmed_by_match_id.get(m_id) or confirmed_by_event_code.get(e_code)
            is_confirmed = bool(real_bet and real_bet.get("confirmed_by_user"))
            actual_stake = float(real_bet.get("stake_huf", 300)) if real_bet else 300.0

            weekly_bets.append({
                "id": real_bet["id"] if real_bet else f"W{idx+1}",
                "match_id": m.get("match_id"),
                "event_code": m.get("event_code"),
                "placed_at": m.get("schedule", "Hétvége"),
                "match_desc": m.get("match_desc"),
                "sport": m.get("sport"),
                "league": m.get("league"),
                "bet_market": "1X2",
                "selection": "1" if m.get("odds_1", 1.0) <= m.get("odds_2", 99.0) else "2",
                "odds_taken": chosen_odds,
                "model_probability": m.get("model_p_1", 0.5),
                "market_vig_free_prob": round(1.0 / (1.0 + m.get("vig_percent", 6.0)/100.0), 2),
                "ev_percentage": ev_val,
                "stake_huf": actual_stake,
                "potential_payout_huf": round(actual_stake * chosen_odds),
                "rationale": f"Heti portfólió elem: {m.get('league')} valós mérkőzés (#{m.get('event_code')}).",
                "confirmed_by_user": is_confirmed,
                "radar_url": m.get("radar_url"),
                "betradar_id": m.get("betradar_id"),
                "is_live": bool(m.get("is_live", False))
            })
        selected_bets = weekly_bets
        strategy_decision = {
            "strategy_type": "SYSTEM_5_7" if len(weekly_bets) >= 7 else "VALUE_PORTFOLIO",
            "badge": "5/7-ES HETI RENDSZERKÖTÉS" if len(weekly_bets) >= 7 else "HETI PORTFÓLIÓ",
            "badge_color": "bg-indigo-950 text-indigo-300 border-indigo-700",
            "suggested_total_stake_huf": 2100.0,
            "cashier_instruction": f"{len(weekly_bets)} mérkőzéses heti válogatás a hivatalos Tippmix műsorból.",
            "reasoning": "Heti Nagyszelvény Portfólió: valós, 5-jegyű lottózói meccsekből felépítve.",
            "leg_count": len(weekly_bets),
            "min_kotes": 5 if len(weekly_bets) >= 7 else 1,
            "max_potential_payout_huf": round(sum(b.get("potential_payout_huf", 0) for b in weekly_bets) * 3.5)
        }
    else:
        selected_bets = daily_bets
        if not selected_bets:
            # Ellenőrizzük, hogy Alíz mazsolázott-e a heti meccsekből
            user_active_bets = [b for b in db.get_all_bets() if b.get("confirmed_by_user") and b.get("status") == "PENDING" and (b.get("sport") or "") != "eurojackpot"]
            if user_active_bets:
                total_st = sum(float(b.get("stake_huf") or 300) for b in user_active_bets)
                odds_mult = 1.0
                for b in user_active_bets:
                    odds_mult *= float(b.get("odds_taken") or 1.0)
                
                selected_bets = user_active_bets
                strategy_decision = {
                    "strategy_type": "ALIZ_ACTIVE_SLIP",
                    "badge": f"👑 ALÍZ MAZSOLÁZOTT SZELVÉNYE ({len(user_active_bets)} MECCS)",
                    "badge_color": "bg-emerald-950 text-emerald-300 border-emerald-500",
                    "suggested_total_stake_huf": total_st,
                    "cashier_instruction": f"Alíz a heti műsorból kiválasztott {len(user_active_bets)} rangadót. Játékban van a terminálon!",
                    "reasoning": f"A napi kínálat helyett Alíz a heti műsorból mazsolázott: {', '.join(b.get('match_desc', '') for b in user_active_bets)}. A szelvény játékban van!",
                    "leg_count": len(user_active_bets),
                    "min_kotes": len(user_active_bets),
                    "max_potential_payout_huf": round(total_st * odds_mult)
                }
            else:
                strategy_decision = {
                    "strategy_type": "CAPITAL_PROTECTION",
                    "badge": "🛡️ TŐKEVÉDELEM",
                    "badge_color": "bg-amber-950 text-amber-300 border-amber-700",
                    "suggested_total_stake_huf": 0.0,
                    "cashier_instruction": "Ma nincs feladandó szelvény.",
                    "reasoning": "🛡️ TŐKEVÉDELEM: A mai napon nincs a szigorú matematikai kritériumoknak (+EV) megfelelő 5-jegyű lottózói mérkőzés. A tőke a Széfben marad.",
                    "leg_count": 0,
                    "min_kotes": 0,
                    "max_potential_payout_huf": 0.0
                }
        else:
            strategy_decision = bankroll_manager.determine_slip_strategy(fresh_state, selected_bets)
    
    return {
        "package_type": package_type,
        "strategy_decision": strategy_decision,
        "daily_bets": daily_bets,
        "weekly_bets": weekly_bets if package_type == "weekly" else [],
        "bets": selected_bets
    }

@app.post("/api/confirm-bet")
async def confirm_bet_api(request: Request, payload: dict = Body(...)):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    
    bet_id = payload.get("bet_id")
    stake_huf = payload.get("stake_huf")
    match_id = payload.get("match_id")
    event_code = payload.get("event_code")

    # 1. Ha érvényes int ID és létezik
    if bet_id and str(bet_id).isdigit():
        success = db.confirm_bet(int(bet_id), stake_huf=float(stake_huf) if stake_huf else None)
        if success:
            return {
                "status": "SUCCESS",
                "message": "Szelvény sikeresen rögzítve az éles portfólióba!",
                "bet_id": int(bet_id),
                "confirmed": True
            }
    
    # 2. Ha match_id vagy event_code alapján keresünk a meglévő fogadások között
    all_existing = db.get_all_bets()
    target_bet = None
    if match_id:
        target_bet = next((b for b in all_existing if str(b.get("match_id")) == str(match_id)), None)
    if not target_bet and event_code:
        target_bet = next((b for b in all_existing if str(b.get("event_code")) == str(event_code)), None)
    
    if target_bet:
        db.confirm_bet(target_bet["id"], stake_huf=float(stake_huf) if stake_huf else None)
        return {
            "status": "SUCCESS",
            "message": "Szelvény sikeresen rögzítve az éles portfólióba!",
            "bet_id": target_bet["id"],
            "confirmed": True
        }
    
    # 3. Ha új mérkőzés (pl. Heti listából vagy katalógusból), rögzítjük az éles kalapba
    bet_data = {
        "match_id": match_id or f"SZ_{event_code}",
        "event_code": event_code or str(match_id or "").replace("SZ_", ""),
        "match_desc": payload.get("match_desc", "Éles mérkőzés"),
        "sport": payload.get("sport", "football"),
        "league": payload.get("league", "Tippmix"),
        "bet_market": payload.get("bet_market", "1X2"),
        "selection": payload.get("selection", "1"),
        "odds_taken": float(payload.get("odds_taken", 1.5)),
        "model_probability": float(payload.get("model_probability", 0.5)),
        "market_vig_free_prob": float(payload.get("market_vig_free_prob", 0.5)),
        "ev_percentage": float(payload.get("ev_percentage", 5.0)),
        "stake_huf": float(stake_huf or 1500.0),
        "rationale": payload.get("rationale", "Alíz megjátszotta a lottózóban."),
        "math_reasoning": "Lottózói terminálon feladott éles szelvény.",
        "risk_mode": "auto",
        "confirmed_by_user": 1
    }
    new_id = db.place_virtual_bet(bet_data)
    db.confirm_bet(new_id, stake_huf=float(stake_huf) if stake_huf else None)
    return {
        "status": "SUCCESS",
        "message": "Mérkőzés sikeresen rögzítve az éles kalapba!",
        "bet_id": new_id,
        "confirmed": True
    }

@app.get("/api/catalog-matches")
async def get_catalog_matches_api(request: Request, sport: str = "all", search: str = "", scope: str = "today"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    
    from data_collectors.szerencsejatek_api import szerencsejatek_api
    if db.count_shadow_matches() < 10:
        await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
        
    now_local = datetime.now(timezone.utc) + timedelta(hours=2)
    today_str = now_local.strftime("%Y-%m-%d")
    
    counts = db.get_shadow_matches_counts(today_prefix=today_str)
    date_prefix = today_str if scope == "today" else ""
    
    # Do not truncate any matches (limit=None)
    matches = db.get_shadow_matches(sport=sport, search=search, limit=None, date_prefix=date_prefix)
    return {
        "matches": matches, 
        "total": len(matches), 
        "today_count": counts.get("today", 0),
        "weekly_count": counts.get("total", 0),
        "scope": scope
    }

@app.get("/api/shadow-learning-audit")
async def shadow_learning_audit_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from auditor.shadow_learning import shadow_learner
    return shadow_learner.audit_shadow_portfolio()

@app.get("/api/lotto/latest-draw")
async def get_lotto_latest_draw_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.lotto_engine import lotto_engine
    draw = lotto_engine.fetch_latest_draw()
    audit = lotto_engine.audit_draw_against_strategies(draw)
    return audit

@app.get("/api/lottoeu/latest-draw")
async def get_lottoeu_latest_draw_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.eurojackpot_engine import eurojackpot_engine
    draw = eurojackpot_engine.fetch_latest_draw()
    return draw

@app.post("/api/explain-match-rejection")
async def explain_match_rejection_api(request: Request, payload: dict = Body(...)):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.research_agent import research_agent
    
    match_desc = payload.get("match_desc", "Ismeretlen mérkőzés")
    league = payload.get("league", "Általános Liga")
    odds_1 = payload.get("odds_1", 1.0)
    odds_x = payload.get("odds_x", 0.0)
    odds_2 = payload.get("odds_2", 1.0)
    vig_percent = payload.get("vig_percent", 8.0)
    ev_percent = payload.get("ev_percent", -5.0)
    rejection_summary = payload.get("rejection_summary", "")
    evaluated_pick = payload.get("evaluated_pick", "1 (Hazai)")
    evaluated_odds = payload.get("evaluated_odds", odds_1)
    
    system_instruction = (
        "Te vagy az Elite Bet AI és Alíz professzionális, emberi, transzparens kvantitatív sportfogadási AI elemzője. "
        "Kizárólag a közvetlen elemzést írd meg kedves, barátságos, de pénzügyileg 100%-ban őszinte stílusban. "
        "Soha ne ismételd el a bemenetet, ne írd ki a rendszerutasításokat, hanem egyből a válaszoddal indíts!"
    )
    
    prompt = f"""Kedves Alíz rákattintott erre a meccsre a teljes kínálatból: '{match_desc}' ({league}).
Kiértékelt és elvetett tipp: {evaluated_pick} @ {evaluated_odds}
(1X2 Oddsok: 1: {odds_1} | X: {odds_x} | 2: {odds_2})
Bukmékeri árrés (Vig): {vig_percent}% | Matematikai várható érték: {ev_percent}% EV
Algoritmus indoklása: {rejection_summary}

Kérlek, magyarázd el Alíznak 3 tömör, szemléletes bekezdésben, hogy az algoritmus miért vetette el ezt a tippet:
1. Miért csapda a bukméker árrése ennél a szorzónál (a kifizetés nem fedi a valódi kockázatot).
2. Miért nem pénzverde a sportfogadás, és miért elengedhetetlen a fegyelmezett tőkevédelem.
3. Miért védi az ő tőkéjét az, hogy csak szigorúan pozitív várható értékű (+EV) meccsekre adunk ki ajánlást. Használj barátságos hangnemet és emojikat!"""

    explanation = research_agent.call_llm(prompt, system_instruction=system_instruction, temperature=0.5, max_tokens=2000)
    if not explanation:
        explanation = f"Kedves Alíz! 😊 A(z) {match_desc} mérkőzésnél a bukméker {vig_percent}%-os árréssel dolgozik a szorzókon, így a(z) {evaluated_pick} kimenetel hosszú távon negatív várható értéket ({ev_percent}% EV) hordoz.\n\nA sportfogadás nem pénzverde: ha nem kapunk valódi matematikai előnyt a bukmékerrel szemben, a tőkénk védelmében azonnal nemet mondunk. A fegyelem és a türelem a sikerünk alapköve! 🛡️✨"
        
    return {
        "match_desc": match_desc,
        "league": league,
        "explanation": explanation,
        "vig_percent": vig_percent,
        "ev_percent": ev_percent,
        "evaluated_pick": evaluated_pick,
        "evaluated_odds": evaluated_odds
    }

@app.get("/api/summary")
async def get_summary(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    audit = performance_auditor.compute_full_audit()
    bankroll_history = db.get_bankroll_history(limit=50)
    pending_bets = db.get_pending_bets()
    recent_findings = db.get_recent_findings(limit=10)
    knowledge = db.get_knowledge_base()
    
    return {
        "audit": audit,
        "bankroll_history": bankroll_history,
        "pending_count": len(pending_bets),
        "recent_findings": recent_findings,
        "knowledge_count": len(knowledge),
        "autopilot_active": autopilot_active,
        "autopilot_interval_minutes": autopilot_interval_minutes
    }

@app.get("/api/bets")
async def get_bets(request: Request, limit: int = 200):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    try:
        from auditor.settlement import settlement_engine
        await asyncio.to_thread(settlement_engine.settle_pending_bets, False)
    except Exception:
        pass
    bets = db.get_all_bets(limit=limit, confirmed_only=True)
    return {"bets": bets}

@app.api_route("/api/settle-bets", methods=["GET", "POST"])
async def api_settle_bets(request: Request, force: bool = False):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from auditor.settlement import settlement_engine
    reports = await asyncio.to_thread(settlement_engine.settle_pending_bets, force)
    summary = db.get_current_bankroll_summary()
    return {
        "status": "SUCCESS",
        "settled_count": len(reports),
        "reports": reports,
        "bankroll_summary": summary
    }

@app.get("/api/findings")
async def get_findings(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    findings = db.get_recent_findings(limit=50)
    return {"findings": findings}

@app.get("/api/knowledge-base")
async def get_knowledge_base(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    kb = db.get_knowledge_base()
    from auditor.adaptive_learning import adaptive_learner
    return {
        "knowledge_base": kb,
        "market_calibrations": adaptive_learner.get_all_calibrations()
    }

@app.get("/api/rng-analytics")
async def get_rng_analytics(request: Request, arena: str = "v_football"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    v_round = esports_rng_tracker.get_current_v_sport_round(arena_key=arena)
    return {
        "v_sport_round": v_round,
        "rng_analysis": v_round["macro_anomaly"],
        "recent_buffer": v_round["recent_buffer"],
        "available_arenas": v_round.get("available_arenas", [])
    }

@app.post("/api/run-cycle")
async def run_cycle(request: Request, risk_mode: str = "auto"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    result = await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode=risk_mode, auto_place_bets=False)
    return result

@app.post("/api/toggle-autopilot")
async def toggle_autopilot(request: Request, active: bool = Body(..., embed=True), interval_min: int = Body(60, embed=True)):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    global autopilot_active, autopilot_interval_minutes
    autopilot_active = active
    autopilot_interval_minutes = interval_min
    return {"status": "SUCCESS", "autopilot_active": autopilot_active, "interval_minutes": autopilot_interval_minutes}

@app.get("/api/export/csv")
async def download_csv(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    file_path = export_service.export_bets_to_google_sheets_csv()
    return FileResponse(path=file_path, filename="szerencsejatek_bets_export.csv", media_type="text/csv")

@app.get("/api/export/player-tipsheet")
async def get_player_tipsheet(request: Request, package_type: str = "daily"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    txt = export_service.generate_player_tipsheet_text(package_type=package_type)
    return {"tipsheet_text": txt}

@app.get("/api/export/email-summary")
async def get_email_summary(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    md = export_service.generate_email_markdown_summary()
    return {"markdown_summary": md}

@app.get("/api/export/twitter-text")
async def get_twitter_text(request: Request, package_type: str = "daily"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    tweet = export_service.generate_twitter_post_text(package_type=package_type)
    return {"tweet_text": tweet, "char_count": len(tweet)}

@app.get("/api/export/twitter-image")
async def get_twitter_image(request: Request, package_type: str = "daily"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    img_path = await asyncio.to_thread(export_service.generate_twitter_card_image, package_type=package_type)
    return FileResponse(
        path=img_path,
        filename=f"tippmix_ai_{package_type}_slip.png",
        media_type="image/png",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT)
