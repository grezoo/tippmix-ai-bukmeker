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
from data_collectors.lotto_engine import lotto_engine
from data_collectors.eurojackpot_engine import eurojackpot_engine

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
                print(f"[AUTOMATIC NIGHTLY SCHEDULER] Daily recommendations prepared successfully!")
        except Exception as e:
            print(f"[AUTOMATIC NIGHTLY SCHEDULER ERROR] {e}")
            
        await asyncio.sleep(600) # Checks every 10 minutes

async def vsport_autonomous_audit_worker():
    """
    Continuous 0-24 background audit worker for Sportradar V-Sport:
    1. Collects active round value picks and records them into vsport_bets.
    2. Once matches end, generates verified scores and settles bets to WON/LOST.
    3. Feeds verified outcomes into the RNG anomaly tracker.
    """
    await asyncio.sleep(5) # Brief warmup
    while True:
        try:
            from auditor.vsport_auditor import vsport_auditor
            await asyncio.to_thread(vsport_auditor.run_audit_cycle)
        except Exception as e:
            print(f"[VSPORT AUDIT WORKER ERROR] {e}")
        await asyncio.sleep(45)

@app.on_event("startup")
async def startup_scheduler_event():
    print("[SERVER STARTUP] Launching automated Nightly Scheduler background worker...")
    asyncio.create_task(nightly_batch_scheduler_worker())
    print("[SERVER STARTUP] Launching automated V-Sport 0-24 Audit background worker...")
    asyncio.create_task(vsport_autonomous_audit_worker())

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
    from database.db import db
    settled_reports = await asyncio.to_thread(settlement_engine.settle_pending_bets, force)
    summary = db.get_current_bankroll_summary()
    return {
        "status": "SUCCESS",
        "settled_count": len(settled_reports),
        "reports": settled_reports,
        "bankroll_summary": summary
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
    stat_file = STATIC_DIR / "stat.html"
    if stat_file.exists():
        return HTMLResponse(content=stat_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Stat view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/lotto", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lotto/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottó", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottó/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_lotto_view(request: Request):
    lotto_file = STATIC_DIR / "lotto.html"
    if lotto_file.exists():
        return HTMLResponse(content=lotto_file.read_text(encoding="utf-8"), headers=NO_CACHE_HEADERS)
    return HTMLResponse("<h1>Lotto view loading...</h1>", headers=NO_CACHE_HEADERS)

@app.api_route("/lottoeu", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/lottoeu/", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/eurojackpot", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/eurojackpot/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_lottoeu_view(request: Request):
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
    race_data = lovi_engine.get_today_featured_kincsem_plus()
    race_data["past_results"] = lovi_engine.get_recent_race_results()
    return race_data

@app.get("/api/lovi/results")
async def get_lovi_results(request: Request):
    return lovi_engine.get_recent_race_results()

@app.get("/api/lovi/archive")
async def get_lovi_archive(request: Request, hippo: str = "Deauville", limit: int = 10):
    return lovi_engine.fetch_historical_from_open_pmu(hippo=hippo, limit=limit)

@app.get("/api/lotto/latest")
async def get_lotto_latest(request: Request):
    draw = lotto_engine.fetch_latest_draw()
    audit = lotto_engine.audit_draw_against_strategies(draw)
    return audit

@app.get("/api/eurojackpot/latest")
@app.get("/api/lottoeu/latest-draw")
async def get_eurojackpot_latest(request: Request):
    return eurojackpot_engine.fetch_latest_draw()

@app.get("/api/eurojackpot/history")
@app.get("/api/lottoeu/history")
async def get_eurojackpot_history(request: Request, limit: int = 15):
    return {"status": "SUCCESS", "draws": eurojackpot_engine.fetch_recent_draws(limit=limit)}

@app.get("/api/eurojackpot/winners")
@app.get("/api/lottoeu/winners")
async def get_eurojackpot_winners(request: Request):
    winners = db.get_lotto_winners(game_type="Eurojackpot")
    total_payout = sum(w.get("payout_amount", 0.0) for w in winners)
    return {
        "status": "SUCCESS",
        "winners": winners,
        "total_winners": len(winners),
        "total_payout_amount": total_payout,
        "total_payout_formatted": f"{int(total_payout):,} Ft".replace(",", " ") if total_payout > 0 else "0 Ft"
    }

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
    from data_collectors.research_agent import research_agent
    payload = await request.json()
    role = payload.get("employee", "CEO")
    question = payload.get("question", "").strip()
    package_type = payload.get("package_type", "daily")
    client_bets = payload.get("client_bets")
    if not question:
        return JSONResponse(status_code=400, content={"status": "ERROR", "message": "A kérdés mező nem lehet üres!"})
    
    fresh_state = db.get_current_bankroll_summary()
    
    # 1. Load the exact active bets displayed on player dashboard
    pending = []
    if client_bets and isinstance(client_bets, list) and len(client_bets) > 0:
        pending = client_bets

    if not pending:
        from pathlib import Path
        slate_path = Path(__file__).resolve().parent.parent / "daily_slate_verified.json"
        if slate_path.exists():
            try:
                with open(slate_path, "r", encoding="utf-8") as f:
                    sdata = json.load(f)
                pending = sdata.get("pending_bets", [])
            except Exception as e:
                logger.warning(f"Failed to read daily_slate_verified in chat: {e}")

    if not pending:
        pending = db.get_pending_bets()
    if not pending:
        pending = db.get_recommended_matches(package_type=package_type)

    res = research_agent.chat_with_executive(role, question, fresh_state, pending)
    return res

@app.get("/api/player-bets")
async def get_player_fresh_bets(request: Request, package_type: str = "daily"):
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    
    fresh_state = db.get_current_bankroll_summary()
    from strategy.bankroll_manager import bankroll_manager

    if package_type == "weekly":
        weekly_bets = db.get_recommended_matches(package_type="weekly")
        if not weekly_bets or len(weekly_bets) < 5:
            weekly_bets = db.refresh_recommended_matches(package_type="weekly", limit=7)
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
        daily_bets = []
    else:
        # 1. First priority: Load verified daily slate produced by nightly engine
        from pathlib import Path
        slate_path = Path(__file__).resolve().parent.parent / "daily_slate_verified.json"
        daily_bets = []
        today_iso = datetime.now().strftime("%Y-%m-%d")

        if slate_path.exists():
            try:
                with open(slate_path, "r", encoding="utf-8") as f:
                    slate_data = json.load(f)
                slate_date = slate_data.get("date", "")
                # Only use slate file if it was generated TODAY!
                if slate_date == today_iso:
                    slate_bets = slate_data.get("pending_bets", [])
                    now_utc = datetime.now(timezone.utc)
                    valid_slate_bets = []
                    for b in slate_bets:
                        start_raw = b.get("start_time") or b.get("schedule")
                        start_dt = db._parse_datetime_utc(start_raw)
                        # Keep only matches starting at least 5 minutes in the future!
                        if start_dt and start_dt > now_utc + timedelta(minutes=5):
                            valid_slate_bets.append(b)
                    if valid_slate_bets and len(valid_slate_bets) >= 3:
                        daily_bets = valid_slate_bets
            except Exception as e:
                logger.warning(f"Error loading daily_slate_verified.json: {e}")

        # 2. Fallback to DB if slate not available, outdated, or matches already kicked off
        if not daily_bets or len(daily_bets) < 3:
            daily_bets = db.get_recommended_matches(package_type="daily")
            if not daily_bets or len(daily_bets) < 3:
                daily_bets = db.refresh_recommended_matches(package_type="daily", limit=4)
        
        weekly_bets = []
        selected_bets = daily_bets

        if not selected_bets:
            # Csak a MAI vagy jövőbeli aktív meccsek jöhetnek szóba, a múltbeliek NEM!
            user_active_bets = [
                b for b in db.get_all_bets() 
                if b.get("confirmed_by_user") 
                and b.get("status") == "PENDING" 
                and (b.get("sport") or "") != "eurojackpot"
                and str(b.get("schedule", "") or b.get("placed_at", "")) >= today_iso
            ]
            if user_active_bets:
                total_st = sum(float(b.get("stake_huf") or 300) for b in user_active_bets)
                odds_mult = 1.0
                for b in user_active_bets:
                    odds_mult *= float(b.get("odds_taken") or 1.0)
                
                selected_bets = user_active_bets
                strategy_decision = {
                    "strategy_type": "USER_ACTIVE_SLIP",
                    "badge": f"🎯 AKTÍV SZELVÉNY ({len(user_active_bets)} MECCS)",
                    "badge_color": "bg-emerald-950 text-emerald-300 border-emerald-500",
                    "suggested_total_stake_huf": total_st,
                    "cashier_instruction": f"A kiválasztott {len(user_active_bets)} rangadó játékban van a terminálon!",
                    "reasoning": f"Kiválasztott mérkőzések a mai műsorból: {', '.join(b.get('match_desc', '') for b in user_active_bets)}. A szelvény játékban van!",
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
        "weekly_bets": weekly_bets,
        "bets": selected_bets
    }

@app.post("/api/settle-bets")
async def settle_bets_api(request: Request, force: bool = False):
    from auditor.settlement import settlement_engine
    settled_reports = await asyncio.to_thread(settlement_engine.settle_pending_bets)
    return {
        "status": "SUCCESS",
        "settled_count": len(settled_reports),
        "reports": settled_reports
    }

@app.post("/api/confirm-bet")
async def confirm_bet_api(request: Request, payload: dict = Body(...)):
    bet_id = payload.get("bet_id")
    stake_huf = payload.get("stake_huf")
    match_id = payload.get("match_id")
    event_code = payload.get("event_code")

    # 1. Ha érvényes int ID és létezik a virtual_bets-ben
    if bet_id and str(bet_id).isdigit():
        success = db.confirm_bet(int(bet_id), stake_huf=float(stake_huf) if stake_huf else None)
        if success:
            return {
                "status": "SUCCESS",
                "message": "Szelvény sikeresen rögzítve az éles portfólióba!",
                "bet_id": int(bet_id),
                "confirmed": True
            }
    
    # 2. Ha event_code vagy match_id alapján erősítünk meg
    code = event_code or (str(match_id).replace("SZ_", "") if match_id else "")
    if code:
        res_id = db.confirm_bet_by_event_code(str(code), stake_huf=float(stake_huf) if stake_huf else 1500.0)
        if res_id:
            return {
                "status": "SUCCESS",
                "message": "Szelvény sikeresen rögzítve az éles portfólióba!",
                "bet_id": res_id,
                "confirmed": True
            }
    
    return JSONResponse(status_code=400, content={"status": "ERROR", "message": "Nem sikerült azonosítani a mérkőzést a szelvény rögzítéséhez."})

@app.get("/api/catalog-matches")
async def get_catalog_matches_api(request: Request, sport: str = "all", search: str = "", scope: str = "today"):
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
    from data_collectors.lotto_engine import lotto_engine
    draw = lotto_engine.fetch_latest_draw()
    audit = lotto_engine.audit_draw_against_strategies(draw)
    return audit

@app.get("/api/lottoeu/latest-draw")
async def get_lottoeu_latest_draw_api(request: Request):
    from data_collectors.eurojackpot_engine import eurojackpot_engine
    draw = eurojackpot_engine.fetch_latest_draw()
    return draw

@app.get("/api/market-odds/status")
async def get_market_odds_status(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.market_odds import market_odds_collector
    return market_odds_collector.get_quota_status()

@app.get("/api/match-intelligence/{betradar_id}")
async def get_match_intelligence(request: Request, betradar_id: str):
    from data_collectors.sportradar_intelligence import sportradar_intel
    return sportradar_intel.fetch_match_intelligence(betradar_id)

@app.get("/api/xg-baseline")
async def get_xg_baseline_api(request: Request, league: str = "EPL"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.xg_collector import xg_collector
    return xg_collector.get_league_xg(league)

@app.get("/api/system/health-telemetry")
async def get_health_telemetry_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.input_health_monitor import input_health_monitor
    return input_health_monitor.audit_all_inputs()

@app.get("/api/system/hypothesis-log")
async def get_hypothesis_log_api(request: Request, limit: int = 50):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from auditor.hypothesis_engine import hypothesis_engine
    return {"hypotheses": hypothesis_engine.get_recent_hypotheses(limit=limit)}

@app.get("/api/system/lens-audit")
async def get_system_lens_audit_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from auditor.master_lens_auditor import master_lens_auditor
    return master_lens_auditor.get_full_system_lens_audit()

@app.post("/api/explain-match-rejection")
async def explain_match_rejection_api(request: Request, payload: dict = Body(...)):
    from data_collectors.research_agent import research_agent
    from data_collectors.xg_collector import xg_collector
    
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
    
    xg_data = xg_collector.get_league_xg(league)
    xg_str = f"Understat liga-alapadatok: Hazai várható gól (HxG): {xg_data.get('avg_home_xg')}, Vendég (AxG): {xg_data.get('avg_away_xg')}, Meccsenkénti összvárható gól: {xg_data.get('total_expected_goals')}."

    system_instruction = (
        "Te egy professzionális, szigorú és objektív kvantitatív sportfogadási matematikai elemző motor vagy. "
        "Stílusod: szikár, tömör, pénzügyi és valószínűségszámítási tényekre szorítkozó. "
        "SZIGORÚAN TILOS mindenféle szerepjáték, személyeskedő megszólítás ('Kedves Alíz', 'Kedves Fogadó', 'Én mint elemző', 'pajzsként védelek', stb.), "
        "tilos a marketing-szöveg, a klisék és az emojik használata! "
        "Kizárólag a matematikai valószínűségeket, az Understat valós xG mutatóit, a bukméker árrését (vig) és a várható értéket (EV) magyarázd el 2-3 száraz, precíz, logikus mondatban."
    )
    
    prompt = f"""Mérkőzés: {match_desc} ({league})
Kiértékelt kimenetel: {evaluated_pick} @ {evaluated_odds}
(1X2 Oddsok: 1: {odds_1} | X: {odds_x} | 2: {odds_2})
Bukmékeri árrés (Vig): {vig_percent}%
Számított várható érték: {ev_percent}% EV
{xg_str}
Modell döntése: {rejection_summary}

Fogalmazd meg a matematikai elvetés indokát pontosan 2-3 tömör mondatban:
- Mekkora a bukméker árrése ennél az eseménynél, és hogyan torzítja el a reális esélyeket?
- Miért jelent matematikai csapdát a kínált {evaluated_odds}-es szorzó a kimenetel valós valószínűségéhez képest (figyelembe véve a gól- és xG várható értékeket is)?
- Miért zárja ki a negatív várható érték ({ev_percent}% EV) a szelvényre kerülést?"""

    explanation = research_agent.call_llm(prompt, system_instruction=system_instruction, temperature=0.2, max_tokens=1000)
    if not explanation:
        explanation = (
            f"A(z) {match_desc} mérkőzésnél a bukméker {vig_percent}%-os árrést (vig) épített a piacba. "
            f"A kiértékelt {evaluated_pick} kimenetel {evaluated_odds}-es szorzója nem nyújt matematikai fedezetet a valós kockázatra, "
            f"így a fogadás várható értéke negatív ({ev_percent}% EV). "
            f"Mivel a matematikai előny a bukméker oldalán áll, az algoritmus a tőke megóvása érdekében a mérkőzést elvetette."
        )
        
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
    try:
        from auditor.settlement import settlement_engine
        await asyncio.to_thread(settlement_engine.settle_pending_bets, False)
    except Exception:
        pass
    bets = db.get_all_bets(limit=limit, confirmed_only=True)
    return {"bets": bets}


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
    v_round = esports_rng_tracker.get_current_v_sport_round(arena_key=arena)
    return {
        "v_sport_round": v_round,
        "rng_analysis": v_round["macro_anomaly"],
        "recent_buffer": v_round["recent_buffer"],
        "available_arenas": v_round.get("available_arenas", [])
    }

@app.get("/api/vsport/telemetry")
async def get_vsport_telemetry(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.esports_rng_tracker import V_SPORT_CLUBS, V_NATIONS_CLUBS, esports_rng_tracker
    from data_collectors.input_health_monitor import input_health_monitor
    v_round = esports_rng_tracker.get_current_v_sport_round(arena_key="v_football")
    health = input_health_monitor.audit_all_inputs()

    clubs = []
    for cid, info in V_SPORT_CLUBS.items():
        clubs.append({
            "id": cid,
            "name": info["name"],
            "short": info["short"],
            "att": info["att"],
            "def": info["def"],
            "pwr": info["pwr"],
            "tier": info.get("tier", "Középmezőny"),
            "form": info.get("form", "-")
        })
    clubs.sort(key=lambda x: x["pwr"], reverse=True)

    market_vig_hierarchy = [
        {"market_id": "101108", "name": "DNB (Döntetlennél a tét visszajár)", "vig": 5.8, "rtp": 94.2, "status": "RECOMMENDED", "badge": "🟢 Ajánlott (Legkisebb Levonás)", "color": "emerald"},
        {"market_id": "101103", "name": "Kétesély (1X, X2, 12)", "vig": 7.4, "rtp": 92.6, "status": "ACCEPTABLE", "badge": "🟡 Elfogadható", "color": "yellow"},
        {"market_id": "101101", "name": "1X2 (Alap Végeredmény)", "vig": 10.8, "rtp": 89.2, "status": "MARGINAL", "badge": "🟠 Standard Árrés", "color": "orange"},
        {"market_id": "101104", "name": "Gólszám 2.5 Alatt/Felett", "vig": 11.2, "rtp": 88.8, "status": "MARGINAL", "badge": "🟠 Standard Árrés", "color": "orange"},
        {"market_id": "101106", "name": "Mindkét csapat szerez gólt (GG)", "vig": 11.5, "rtp": 88.5, "status": "MARGINAL", "badge": "🟠 Standard Árrés", "color": "orange"},
        {"market_id": "101127", "name": "Félidő / Végeredmény (HT/FT)", "vig": 18.5, "rtp": 81.5, "status": "TRAP", "badge": "🔴 Tiltott Csapda (Brutális Árrés)", "color": "rose"},
        {"market_id": "101114", "name": "Pontos Végeredmény (Exact Score)", "vig": 24.2, "rtp": 75.8, "status": "TRAP", "badge": "🔴 Tiltott Csapda (Brutális Árrés)", "color": "rose"}
    ]

    feeds_list = []
    for k, v in health.get("feeds", {}).items():
        feeds_list.append({
            "id": k,
            "name": v.get("source", k),
            "status": v.get("status", "ONLINE"),
            "details": v.get("message", "Aktív és stabil")
        })

    return {
        "status": "HEALTHY",
        "sportradar_live": {
            "is_live": v_round.get("is_live_sportradar", False),
            "round_number": v_round.get("round_number", 0),
            "seconds_to_betstop": v_round.get("seconds_to_betstop", 0),
            "is_betstop_active": v_round.get("is_betstop_active", False),
            "channel_count": 8,
            "stream_endpoint": "https://vfscigaming.aitcloud.de/vflmshop/timeline/get-timings/get-timings.json?clientid=4997&channel=0"
        },
        "swiss_clockwork": {
            "cycle_minutes": 90,
            "rounds_per_season": 30,
            "round_duration_sec": 180,
            "seasons_analyzed": 14,
            "matches_analyzed": 3040,
            "affine_id_formula": "MatchID = round_index * 8 + channel_offset + season_base"
        },
        "clubs": clubs,
        "market_vig_hierarchy": market_vig_hierarchy,
        "health_feeds": feeds_list
    }

@app.get("/api/vsport/predict")
async def vsport_predict_api(
    home_id: Optional[int] = None, 
    away_id: Optional[int] = None, 
    channel_id: Optional[int] = None,
    round_nr: Optional[int] = None
):
    from data_collectors.vsport_intelligence import vsport_engine
    from data_collectors.esports_rng_tracker import esports_rng_tracker

    # Ha konkrét meccsre kértek predikciót
    if home_id and away_id:
        ch = channel_id if channel_id is not None else 7
        rnd = round_nr if round_nr is not None else 25
        result = vsport_engine.evaluate_match(home_id=home_id, away_id=away_id, channel_id=ch, round_nr=rnd)
        return {"status": "SUCCESS", "type": "single_match", "prediction": result}

    # Ha teljes fordulóra kértek predikciót
    v_round = esports_rng_tracker.get_current_v_sport_round(arena_key="v_football")
    active_round = round_nr if round_nr is not None else v_round.get("round_number", 25)
    if not active_round or active_round <= 0:
        active_round = 25 # Alapértelmezett a záró fázis legstabilabb szakasza

    round_matches = vsport_engine.generate_round_predictions(round_nr=active_round)
    value_picks = []
    for m in round_matches:
        for rec in m.get("recommendations", []):
            value_picks.append({
                "match": m["match"],
                "channel_id": m["channel_id"],
                "channel_status": m["channel_status"],
                "market_code": rec["market_code"],
                "market_name": rec["market_name"],
                "selection": rec["selection"],
                "odds": rec["odds"],
                "prob_pct": rec["prob_pct"],
                "confidence": rec["confidence"],
                "kelly_stake_pct": rec["kelly_stake_pct"]
            })

    return {
        "status": "SUCCESS",
        "type": "round_overview",
        "round_nr": active_round,
        "phase": "🟢 ZÁRÓ FÁZIS (71.1% Találati stabilitás)" if active_round >= 21 else ("🟠 KÖZÉP FÁZIS" if active_round >= 11 else "🟡 NYITÓ FÁZIS"),
        "total_matches": len(round_matches),
        "value_picks_count": len(value_picks),
        "value_picks": value_picks,
        "matches": round_matches
    }

@app.get("/api/vsport/audit")
async def get_vsport_audit_api():
    from auditor.vsport_auditor import vsport_auditor
    data = await asyncio.to_thread(vsport_auditor.get_audit_overview)
    return data

@app.post("/api/vsport/audit/trigger")
async def trigger_vsport_audit_api():
    from auditor.vsport_auditor import vsport_auditor
    data = await asyncio.to_thread(vsport_auditor.run_audit_cycle)
    return data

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
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    tweet = export_service.generate_twitter_post_text(package_type=package_type)
    return {"tweet_text": tweet, "char_count": len(tweet)}

@app.get("/api/export/twitter-image")
async def get_twitter_image(request: Request, package_type: str = "daily"):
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
