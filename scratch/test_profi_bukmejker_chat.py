import sys
sys.stdout.reconfigure(encoding='utf-8')

sys.path.append(r"C:\Users\grezo\.gemini\antigravity\scratch\autonomous_betting_agent")
from database.db import db
from data_collectors.research_agent import research_agent

print("========================================================================")
print("PROFI BUKMÉKER & ELEMZŐ SZEMÉLYISÉG ÉS TUDÁS TESZTELÉSE")
print("========================================================================")

fresh_state = db.get_current_bankroll_summary()
pending = db.get_pending_bets()

questions = [
    ("CEO", "Mit gondolsz egy 12.00-es meglepetés odds megjátszásáról a szelvényen?"),
    ("CEO", "Mesélj egy kicsit: mi a jó albán fagyi titka, és hogy látod Beethovent egy villamosmérnök szemével?")
]

for role, q in questions:
    print(f"\n👤 Felhasználó: \"{q}\"")
    resp = research_agent.chat_with_executive(role, q, fresh_state, pending)
    print(f"🤖 AI Válasz ({resp.get('employee_name')}):")
    print(f"   {resp.get('answer')}\n")
    print("-" * 80)
