"""
FastAPI Dashboard Server with Password & PIN Cloud Protection Layer
"""
import os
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
            await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=True)
            last_cycle_timestamp = datetime.now(timezone.utc)
        except Exception:
            pass

last_daily_run_date = None

async def nightly_batch_scheduler_worker():
    """
    Automated Nightly Dealmaker & Settlement Scheduler.
    Runs automatically every night between 04:00 - 06:00 CET without requiring ANY buttons.
    Evaluates yesterday's matches, scans today's fresh Tippmix/SZRT markets, and locks in the 4 daily bets for morning 06:00.
    """
    global last_daily_run_date, last_cycle_timestamp
    while True:
        try:
            now_utc = datetime.now(timezone.utc)
            now_local = now_utc + timedelta(hours=2) # Budapest CET/CEST
            today_str = now_local.strftime("%Y-%m-%d")
            
            # If between 04:00 and 06:00 AM and haven't run today's morning cycle:
            if 4 <= now_local.hour <= 6 and last_daily_run_date != today_str:
                print(f"[AUTOMATIC NIGHTLY SCHEDULER] Running daily morning analysis for {today_str} at {now_local.strftime('%H:%M:%S')}...")
                await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=True)
                last_daily_run_date = today_str
                last_cycle_timestamp = datetime.now(timezone.utc)
                print(f"[AUTOMATIC NIGHTLY SCHEDULER] Daily bets locked and ready for Alíz at 06:00 AM!")
        except Exception as e:
            print(f"[AUTOMATIC NIGHTLY SCHEDULER ERROR] {e}")
            
        await asyncio.sleep(600) # Checks every 10 minutes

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
        db.upsert_shadow_matches(CATALOG_MATCHES_SLATE)
        await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 6)
        await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode="auto", auto_place_bets=True)
    except Exception as e:
        print(f"Startup prewarm error: {e}")

@app.on_event("startup")
async def on_startup():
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

WEEKLY_DISTINCT_FIXTURES = [
    {
        "id": "W1", "match_id": "SZ_8410291", "event_code": "8410291", "placed_at": "Péntek 20:45",
        "match_desc": "Arsenal - Chelsea", "sport": "football", "league": "Angol Premier League",
        "bet_market": "1X2", "selection": "1", "odds_taken": 1.85, "model_probability": 0.62,
        "market_vig_free_prob": 0.54, "ev_percentage": 14.8, "stake_huf": 300, "potential_payout_huf": 555,
        "rationale": "Pénteki rangadó: Arsenal otthon kimagasló xG dominanciával bír, a vendég Chelsea védelmi rotációra kényszerül."
    },
    {
        "id": "W2", "match_id": "SZ_5182947", "event_code": "5182947", "placed_at": "Péntek 18:45",
        "match_desc": "Telekom Veszprém - PSG Handball", "sport": "handball", "league": "Férfi Kézilabda Bajnokok Ligája",
        "bet_market": "Hendikep (-2.5)", "selection": "1 (-2.5)", "odds_taken": 1.90, "model_probability": 0.58,
        "market_vig_free_prob": 0.52, "ev_percentage": 10.2, "stake_huf": 300, "potential_payout_huf": 570,
        "rationale": "Kézilabda BL horgony: Veszprém Aréna katlan, a PSG nélkülözi a kezdő kapusát, a hazai hendikep +EV érték."
    },
    {
        "id": "W3", "match_id": "SZ_7329104", "event_code": "7329104", "placed_at": "Szombat 21:00",
        "match_desc": "Real Madrid - Sevilla", "sport": "football", "league": "Spanyol La Liga",
        "bet_market": "1X2", "selection": "1", "odds_taken": 1.55, "model_probability": 0.72,
        "market_vig_free_prob": 0.64, "ev_percentage": 12.5, "stake_huf": 300, "potential_payout_huf": 465,
        "rationale": "Szombati spanyol bázis: A Real Madrid a Bernabéuban 90%-os hazai győzelmi aránnyal bír a Sevilla ellen."
    },
    {
        "id": "W4", "match_id": "SZ_3819204", "event_code": "3819204", "placed_at": "Szombat 15:30",
        "match_desc": "Bayer Leverkusen - RB Leipzig", "sport": "football", "league": "Német Bundesliga",
        "bet_market": "OverUnder_2.5", "selection": "Over", "odds_taken": 1.65, "model_probability": 0.68,
        "market_vig_free_prob": 0.60, "ev_percentage": 13.3, "stake_huf": 300, "potential_payout_huf": 495,
        "rationale": "Bundesliga gólfesztivál: Mindkét csapat xG meccsenként > 2.2, a 2.5 gól feletti opció kimagasló matematikai érték."
    },
    {
        "id": "W5", "match_id": "SZ_6291038", "event_code": "6291038", "placed_at": "Vasárnap 20:45",
        "match_desc": "Inter Milan - Atalanta", "sport": "football", "league": "Olasz Serie A",
        "bet_market": "BTTS", "selection": "Yes", "odds_taken": 1.72, "model_probability": 0.65,
        "market_vig_free_prob": 0.58, "ev_percentage": 11.8, "stake_huf": 300, "potential_payout_huf": 516,
        "rationale": "Vasárnapi olasz csúcsmeccs: Az Atalanta minden idegenbeli meccsén betalál, az Inter támadósora szintén stabil."
    },
    {
        "id": "W6", "match_id": "SZ_9281745", "event_code": "9281745", "placed_at": "Vasárnap 17:00",
        "match_desc": "Wolfsberger AC - Sturm Graz", "sport": "football", "league": "Osztrák Bundesliga",
        "bet_market": "1X2", "selection": "X", "odds_taken": 3.40, "model_probability": 0.35,
        "market_vig_free_prob": 0.29, "ev_percentage": 19.0, "stake_huf": 300, "potential_payout_huf": 1020,
        "rationale": "Döntetlen-klaszter anomália: A két csapat legutóbbi 4 egymás elleni meccséből 3 döntetlennel zárult."
    },
    {
        "id": "W7", "match_id": "SZ_4910283", "event_code": "4910283", "placed_at": "Hétfő 19:30",
        "match_desc": "Judd Trump - Ronnie O'Sullivan", "sport": "snooker", "league": "Snooker World Grand Prix Döntő",
        "bet_market": "Frame Hendikep (+1.5)", "selection": "1 (+1.5)", "odds_taken": 1.80, "model_probability": 0.61,
        "market_vig_free_prob": 0.55, "ev_percentage": 10.9, "stake_huf": 300, "potential_payout_huf": 540,
        "rationale": "Hétfői záró horgony: Trump kimagasló frame-biztonsággal játszik idén, a +1.5 frame hendikep stabil záróelem."
    }
]

@app.get("/api/player-bets")
async def get_player_fresh_bets(request: Request, package_type: str = "daily"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    await ensure_fresh_cycle_if_stale_async(max_age_minutes=180)
    all_pending = db.get_pending_bets()
    
    daily_bets = all_pending[:4]
    weekly_bets = WEEKLY_DISTINCT_FIXTURES
    
    fresh_state = db.get_current_bankroll_summary()
    from strategy.bankroll_manager import bankroll_manager

    if package_type == "weekly":
        selected_bets = weekly_bets
        strategy_decision = {
            "strategy_type": "SYSTEM_5_7",
            "badge": "5/7-ES HETI RENDSZERKÖTÉS",
            "badge_color": "bg-indigo-950 text-indigo-300 border-indigo-700",
            "suggested_total_stake_huf": 2100.0,
            "cashier_instruction": "5/7-es kombináció a 7 kiemelt mérkőzésre (21 kombináció, alaptét 100 Ft -> össztét: 2 100 Ft)",
            "reasoning": "Heti Nagyszelvény Portfólió: 7 napok szerint eloszló rangadó (Péntek-Hétfő). 5 meccs bejövetele esetén már profitábilis, 7/7 esetén a szorzó meghaladja a 65.00-t!",
            "leg_count": 7,
            "min_kotes": 5,
            "max_potential_payout_huf": 137340.0
        }
    else:
        selected_bets = daily_bets
        strategy_decision = bankroll_manager.determine_slip_strategy(fresh_state, selected_bets)
    
    return {
        "package_type": package_type,
        "strategy_decision": strategy_decision,
        "daily_bets": daily_bets,
        "weekly_bets": weekly_bets,
        "bets": selected_bets
    }

CATALOG_MATCHES_SLATE = [
    {
        "id": "CAT_1", "match_id": "SZ_8410291", "event_code": "8410291", "match_desc": "Arsenal - Chelsea",
        "league": "Angol Premier League", "sport": "football", "schedule": "Péntek 20:45",
        "odds_1": 1.85, "odds_x": 3.65, "odds_2": 4.10, "vig_percent": 6.8, "ev_percent": 14.8,
        "status": "SELECTED_DAILY", "badge_text": "💎 KIVÁLASZTVA A NAPI SZELVÉNYRE", "badge_color": "emerald",
        "rejection_summary": "Top +EV értékfogadás a hazai győzelemre."
    },
    {
        "id": "CAT_2", "match_id": "SZ_5182947", "event_code": "5182947", "match_desc": "Telekom Veszprém - PSG Handball",
        "league": "Férfi Kézilabda Bajnokok Ligája", "sport": "handball", "schedule": "Péntek 18:45",
        "odds_1": 1.35, "odds_x": 9.50, "odds_2": 4.20, "vig_percent": 7.1, "ev_percent": 10.2,
        "status": "SELECTED_DAILY", "badge_text": "🥇 KIVÁLASZTVA (-2.5 Hendikep @ 1.90)", "badge_color": "emerald",
        "rejection_summary": "Stabil kézilabda BL horgony hazai hendikeppel."
    },
    {
        "id": "CAT_3", "match_id": "SZ_7329104", "event_code": "7329104", "match_desc": "Real Madrid - Sevilla",
        "league": "Spanyol La Liga", "sport": "football", "schedule": "Szombat 21:00",
        "odds_1": 1.55, "odds_x": 4.20, "odds_2": 6.00, "vig_percent": 6.5, "ev_percent": 12.5,
        "status": "SELECTED_DAILY", "badge_text": "🥇 KIVÁLASZTVA A NAPI SZELVÉNYRE", "badge_color": "emerald",
        "rejection_summary": "90%-os hazai Bernabéu dominancia a Sevilla ellen."
    },
    {
        "id": "CAT_4", "match_id": "SZ_6291038", "event_code": "6291038", "match_desc": "Inter Milan - Atalanta",
        "league": "Olasz Serie A", "sport": "football", "schedule": "Vasárnap 20:45",
        "odds_1": 1.95, "odds_x": 3.50, "odds_2": 3.80, "vig_percent": 7.2, "ev_percent": 11.8,
        "status": "SELECTED_DAILY", "badge_text": "🥈 KIVÁLASZTVA (BTTS Igen @ 1.72)", "badge_color": "emerald",
        "rejection_summary": "Mindkét csapat gólt lő (BTTS) matematikai érték."
    },
    {
        "id": "CAT_5", "match_id": "SZ_9918231", "event_code": "9918231", "match_desc": "FC Barcelona - Getafe",
        "league": "Spanyol La Liga", "sport": "football", "schedule": "Szombat 16:15",
        "odds_1": 1.25, "odds_x": 5.80, "odds_2": 11.00, "vig_percent": 10.8, "ev_percent": -8.4,
        "status": "REJECTED_LOW_ODDS", "badge_text": "❌ ELVETVE: Bukmékeri Csapda (-8.4% EV)", "badge_color": "rose",
        "rejection_summary": "Túl alacsony (1.25) szorzó, 10.8%-os bukmékeri árrés, magas döntetlen kockázat a Getafe bunker ellen."
    },
    {
        "id": "CAT_6", "match_id": "SZ_9918232", "event_code": "9918232", "match_desc": "Manchester City - Everton",
        "league": "Angol Premier League", "sport": "football", "schedule": "Szombat 13:30",
        "odds_1": 1.18, "odds_x": 7.20, "odds_2": 14.50, "vig_percent": 11.2, "ev_percent": -9.8,
        "status": "REJECTED_LOW_ODDS", "badge_text": "❌ ELVETVE: Értéktelen Szorzó (1.18 Odds)", "badge_color": "rose",
        "rejection_summary": "Az 1.18-as odds nem kompenzálja a tőkekockázatot, a bukméker hatalmas árrést épített be."
    },
    {
        "id": "CAT_7", "match_id": "SZ_9918233", "event_code": "9918233", "match_desc": "Bayern München - FC Augsburg",
        "league": "Német Bundesliga", "sport": "football", "schedule": "Szombat 15:30",
        "odds_1": 1.20, "odds_x": 6.50, "odds_2": 12.00, "vig_percent": 9.9, "ev_percent": -7.5,
        "status": "REJECTED_LOW_ODDS", "badge_text": "❌ ELVETVE: Alacsony Odds Trap (-7.5% EV)", "badge_color": "rose",
        "rejection_summary": "Klasszikus lakossági csapda odds. A modellek szerint nem éri meg a Kelly kockázatot."
    },
    {
        "id": "CAT_8", "match_id": "SZ_9918234", "event_code": "9918234", "match_desc": "Ferencváros - Újpest FC",
        "league": "Magyar NB I (Derbi)", "sport": "football", "schedule": "Vasárnap 18:00",
        "odds_1": 1.45, "odds_x": 4.40, "odds_2": 6.50, "vig_percent": 11.8, "ev_percent": -5.2,
        "status": "REJECTED_HIGH_VIG", "badge_text": "❌ ELVETVE: Magas Árrés (11.8% Vig)", "badge_color": "rose",
        "rejection_summary": "A derbi érzelmi faktorai és a Szerencsejáték Zrt. 11.8%-os levonása miatt nincs matematikai előny."
    },
    {
        "id": "CAT_9", "match_id": "SZ_9918235", "event_code": "9918235", "match_desc": "OTP Bank-Pick Szeged - SC Magdeburg",
        "league": "Férfi Kézilabda Bajnokok Ligája", "sport": "handball", "schedule": "Csütörtök 18:45",
        "odds_1": 2.10, "odds_x": 8.50, "odds_2": 1.95, "vig_percent": 8.4, "ev_percent": -2.1,
        "status": "REJECTED_HIGH_VARIANCE", "badge_text": "❌ ELVETVE: Túl Magas Szórás (Coinflip)", "badge_color": "amber",
        "rejection_summary": "Két egyenlő erő küzdelme (50-50% szórás), hiányzik a tiszta piaci félreárazás."
    },
    {
        "id": "CAT_10", "match_id": "SZ_9918236", "event_code": "9918236", "match_desc": "Liverpool - Bournemouth",
        "league": "Angol Premier League", "sport": "football", "schedule": "Szombat 16:00",
        "odds_1": 1.30, "odds_x": 5.50, "odds_2": 8.50, "vig_percent": 9.5, "ev_percent": -6.2,
        "status": "REJECTED_LOW_ODDS", "badge_text": "❌ ELVETVE: Kedvezőtlen Várható Érték", "badge_color": "rose",
        "rejection_summary": "1.30-as szorzónál a bukméker matematikai előnye túl nagy a fogadóval szemben."
    },
    {
        "id": "CAT_11", "match_id": "SZ_9918237", "event_code": "9918237", "match_desc": "Juventus - AS Roma",
        "league": "Olasz Serie A", "sport": "football", "schedule": "Vasárnap 18:00",
        "odds_1": 2.30, "odds_x": 3.10, "odds_2": 3.40, "vig_percent": 7.8, "ev_percent": -3.8,
        "status": "REJECTED_DRAW_TRAP", "badge_text": "❌ ELVETVE: Döntetlen-Csapda (xG < 1.8)", "badge_color": "amber",
        "rejection_summary": "Mindkét edző defenzív taktikája miatt 42% a döntetlen valószínűsége, a kimeneteli oddsok nem érik meg."
    },
    {
        "id": "CAT_12", "match_id": "SZ_3819204", "event_code": "3819204", "match_desc": "Bayer Leverkusen - RB Leipzig",
        "league": "Német Bundesliga", "sport": "football", "schedule": "Szombat 15:30",
        "odds_1": 2.05, "odds_x": 3.60, "odds_2": 3.30, "vig_percent": 6.9, "ev_percent": 13.3,
        "status": "SELECTED_WEEKLY", "badge_text": "👑 KIVÁLASZTVA A HETI SZELVÉNYRE", "badge_color": "emerald",
        "rejection_summary": "Over 2.5 gólfesztivál opció kiváló +13.3% EV-vel a heti portfólióban."
    },
    {
        "id": "CAT_13", "match_id": "SZ_9281745", "event_code": "9281745", "match_desc": "Wolfsberger AC - Sturm Graz",
        "league": "Osztrák Bundesliga", "sport": "football", "schedule": "Vasárnap 17:00",
        "odds_1": 2.90, "odds_x": 3.40, "odds_2": 2.35, "vig_percent": 7.4, "ev_percent": 19.0,
        "status": "SELECTED_WEEKLY", "badge_text": "👑 KIVÁLASZTVA A HETI SZELVÉNYRE", "badge_color": "emerald",
        "rejection_summary": "Döntetlen-klaszter anomália (+19.0% EV) a heti 5/7-es rendszerben."
    },
    {
        "id": "CAT_14", "match_id": "SZ_4910283", "event_code": "4910283", "match_desc": "Judd Trump - Ronnie O'Sullivan",
        "league": "Snooker World Grand Prix Döntő", "sport": "snooker", "schedule": "Hétfő 19:30",
        "odds_1": 1.70, "odds_x": 0.0, "odds_2": 2.15, "vig_percent": 6.2, "ev_percent": 10.9,
        "status": "SELECTED_WEEKLY", "badge_text": "👑 KIVÁLASZTVA A HETI SZELVÉNYRE", "badge_color": "emerald",
        "rejection_summary": "Trump frame-hendikep (+1.5) stabil hétfői záró horgony."
    },
    {
        "id": "CAT_15", "match_id": "SZ_9918238", "event_code": "9918238", "match_desc": "Novak Djokovic - Carlos Alcaraz",
        "league": "Tenisz Grand Slam Döntő", "sport": "tennis", "schedule": "Vasárnap 16:00",
        "odds_1": 1.95, "odds_x": 0.0, "odds_2": 1.85, "vig_percent": 6.8, "ev_percent": -1.5,
        "status": "REJECTED_HIGH_VARIANCE", "badge_text": "❌ ELVETVE: Tökéletes Bukmékeri Egyensúly", "badge_color": "amber",
        "rejection_summary": "A bukméker oddsai pontosan a valós 50-50%-ot tükrözik, nincs kihasználható piaci rés."
    },
    {
        "id": "CAT_16", "match_id": "SZ_9918239", "event_code": "9918239", "match_desc": "Boston Celtics - Los Angeles Lakers",
        "league": "NBA Kosárlabda", "sport": "basketball", "schedule": "Szombat 02:00",
        "odds_1": 1.40, "odds_x": 0.0, "odds_2": 3.00, "vig_percent": 8.9, "ev_percent": -4.8,
        "status": "REJECTED_LOW_ODDS", "badge_text": "❌ ELVETVE: Alacsony Kosár Odds", "badge_color": "rose",
        "rejection_summary": "Hajnali meccs, bizonytalan rotáció, a hazai odds túl alacsony a pontszóródáshoz képest."
    }
]

@app.get("/api/catalog-matches")
async def get_catalog_matches_api(request: Request, sport: str = "all", search: str = ""):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    
    from data_collectors.szerencsejatek_api import szerencsejatek_api
    if db.count_shadow_matches() < 50:
        db.upsert_shadow_matches(CATALOG_MATCHES_SLATE)
        szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=6)
        
    matches = db.get_shadow_matches(sport=sport, search=search, limit=600)
    total_in_db = db.count_shadow_matches()
    return {"matches": matches, "total": len(matches), "total_in_db": total_in_db}

@app.get("/api/shadow-learning-audit")
async def shadow_learning_audit_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from auditor.shadow_learning import shadow_learner
@app.post("/api/sync-catalog")
async def sync_catalog_api(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    from data_collectors.szerencsejatek_api import szerencsejatek_api
    synced = await asyncio.to_thread(szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db, 8)
    return {"status": "SUCCESS", "synced_matches": synced, "total_in_db": db.count_shadow_matches()}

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
    
    prompt = f"""
Te vagy az Elite Bet AI kvantitatív stratégája.
Alíz (a felhasználó) rákattintott a(z) '{match_desc}' ({league}) mérkőzésre a teljes napi kínálatból, és megkérdezte, hogy az algoritmus miért NEM választotta be a hivatalos nyerő szelvénybe.

Mérkőzés adatai:
- Meccs: {match_desc} ({league})
- Szerencsejáték Oddsok: 1: {odds_1} | X: {odds_x} | 2: {odds_2}
- Bukméker árrése (Vig): {vig_percent}%
- Várható érték: {ev_percent}% EV
- Statisztikai ok: {rejection_summary}

SZABÁLYOK:
1. Szólítsd meg Alízt kedvesen, közvetlenül, okosan és barátságosan!
2. Magyarázd el egyszerűen és szemléletesen a döntés hátterét (pl. túl alacsony szorzó, beépített bukmékeri árrés, miért veszélyes, vagy miért döntetlen gyanús a meccs).
3. Legyen a válaszod tömör, tanulságos és élvezetes (kb. 3-4 bekezdés), használj emojikat!
"""
    explanation = research_agent.call_llm(prompt, temperature=0.5, max_tokens=600)
    if not explanation:
        explanation = f"Kedves Alíz! A(z) {match_desc} mérkőzésen a bukméker {vig_percent}%-os árréssel dolgozik, így a felkínált oddsok hosszú távon negatív várható értéket ({ev_percent}% EV) hordoznak. A tőkénk védelmében csak a tiszta matematikai előnnyel bíró meccseket engedjük át a szűrőn!"
        
    return {
        "match_desc": match_desc,
        "league": league,
        "explanation": explanation,
        "vig_percent": vig_percent,
        "ev_percent": ev_percent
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
    bets = db.get_all_bets(limit=limit)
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
    return {"knowledge_base": kb}

@app.get("/api/rng-analytics")
async def get_rng_analytics(request: Request):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    v_round = esports_rng_tracker.get_current_v_sport_round()
    return {
        "v_sport_round": v_round,
        "rng_analysis": v_round["macro_anomaly"],
        "recent_buffer": v_round["recent_buffer"]
    }

@app.post("/api/run-cycle")
async def run_cycle(request: Request, risk_mode: str = "auto"):
    if not is_authenticated(request):
        return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED"})
    result = await asyncio.to_thread(orchestrator.run_full_autonomous_cycle, risk_mode=risk_mode, auto_place_bets=True)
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
