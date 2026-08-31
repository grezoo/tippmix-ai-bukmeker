"""
Main CLI & Application Launcher for Autonomous Bookmaker & Auditor Agent
"""
import os
import sys

# Ensure UTF-8 output encoding on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import argparse
import uvicorn
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

import config
from database.db import db
from agent_orchestrator import orchestrator
from auditor.performance_metrics import performance_auditor
from dashboard.export_service import export_service

console = Console(force_terminal=True, legacy_windows=False)

def run_cli_audit():
    audit = performance_auditor.compute_full_audit()
    pnl_color = "green" if audit['total_pnl_huf'] >= 0 else "red"
    
    console.print(Panel.fit(
        f"[bold green]AUTONÓM SPORTFOGADÁSI & KÖNYVVIZSGÁLÓI AUDIT[/]\n"
        f"Kezdő tőke: [cyan]{audit['starting_bankroll_huf']:,.0f} {audit['currency']}[/] | "
        f"Jelenlegi tőke: [bold green]{audit['current_bankroll_huf']:,.0f} {audit['currency']}[/] | "
        f"Összes P&L: [bold {pnl_color}]{audit['total_pnl_huf']:+,.0f} {audit['currency']}[/]",
        title="Pénzügyi Kivonat"
    ))

    table = Table(title="Portfólió & Modell Kalibrációs Metrikák")
    table.add_column("Metrika", style="cyan")
    table.add_column("Érték", style="bold white")
    table.add_column("Könyvvizsgálói Megjegyzés", style="dim")

    table.add_row("Megtérülés (ROI)", f"{audit['roi_percentage']:+.2f}%", "Alaptőkéhez viszonyított tiszta növekedés")
    table.add_row("Hozam (Yield)", f"{audit['yield_percentage']:+.2f}%", "Megforgatott volumenhez mért hatékonyság")
    table.add_row("Nyerési Arány", f"{audit['win_rate_percentage']:.1f}%", f"{audit['won_count']} nyertes / {audit['settled_bets_count']} lezárt fogadás")
    table.add_row("Maximális Visszaesés (MDD)", f"{audit['max_drawdown_percentage']:.2f}%", "Csúcsértéktől mért tőkecsökkenés")
    table.add_row("Brier Score", f"{audit['brier_score']:.4f}", "Valószínűségi kalibráció (0.00 a tökéletes)")
    table.add_row("Szabad Tőke", f"{audit['free_capital_huf']:,.0f} {audit['currency']}", "Új fogadásokra allokálható egyenleg")
    table.add_row("Lekötött Tőke", f"{audit['locked_capital_huf']:,.0f} {audit['currency']}", "Nyitott fogadások kockáztatott összege")

    console.print(table)

def run_simulation(cycles: int = 5):
    console.print(f"[bold cyan]>> {cycles} heti autonóm fogadási és tanulási ciklus szimulációja indítása 100 000 Ft kezdőtőkével...[/bold cyan]")
    for i in range(1, cycles + 1):
        console.print(f"\n[bold yellow]--- {i}. HÉTI CIKLUS ---[/bold yellow]")
        res = orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=True)
        for log in res["cycle_log"]:
            console.print(f"  {log}")
    
    console.print("\n[bold green]>> Szimuláció sikeresen befejeződött![/bold green]\n")
    run_cli_audit()

def main():
    parser = argparse.ArgumentParser(description="Autonóm Bukméker és Könyvvizsgáló AI")
    parser.add_argument("--dashboard", action="store_true", help="Webes irányítópult indítása")
    parser.add_argument("--cycle", action="store_true", help="Egyetlen autonóm ciklus azonnali lefutása")
    parser.add_argument("--audit", action="store_true", help="Könyvvizsgálói pénzügyi és statisztikai audit kiírása")
    parser.add_argument("--simulate", type=int, nargs="?", const=5, help="Több heti autonóm ciklus szimulálása és tesztelése")
    parser.add_argument("--export-sheets", action="store_true", help="Google Sheets kompatibilis CSV export generálása")
    parser.add_argument("--port", type=int, default=config.PORT, help="Port a webes felülethez")
    parser.add_argument("--host", type=str, default=config.HOST, help="Host a webes felülethez")

    args = parser.parse_args()

    if args.cycle:
        res = orchestrator.run_full_autonomous_cycle(risk_mode="auto")
        for log in res["cycle_log"]:
            console.print(log)
    elif args.audit:
        run_cli_audit()
    elif args.simulate:
        run_simulation(args.simulate)
    elif args.export_sheets:
        path = export_service.export_bets_to_google_sheets_csv()
        console.print(f"[bold green]Google Sheets CSV sikeresen elkészült:[/bold green] {path}")
    else:
        # Default: Launch dashboard server
        console.print(Panel.fit(
            f"[bold green]>> Autonóm Bukméker & Könyvvizsgáló Web Irányítópult[/bold green]\n"
            f"Elérhető a böngésződben: [bold cyan]http://localhost:{args.port}[/bold cyan] vagy [bold cyan]http://127.0.0.1:{args.port}[/bold cyan]\n"
            f"Megosztható a helyi hálózaton a családdal: [cyan]http://<saját_ip_címed>:{args.port}[/cyan]",
            title="Szerencsejáték.hu AI Agent"
        ))
        from dashboard.server import app
        uvicorn.run(app, host=args.host, port=args.port)

if __name__ == "__main__":
    main()
