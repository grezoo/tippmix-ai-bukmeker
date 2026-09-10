import sys
sys.path.insert(0, ".")
from agent_orchestrator import orchestrator
res = orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=False)
print(f"Ciklus sikeresen lefutott!")
print(f"Naplo sorok szama: {len(res.get('cycle_log', []))}")
for l in res.get("cycle_log", []):
    safe_line = l.encode("ascii", "replace").decode("ascii")
    print(" ", safe_line)
print(f"Talalt lehetosegek szama: {len(res.get('opportunities', []))}")
