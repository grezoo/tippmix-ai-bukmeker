import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from database.db import db
from scripts.github_nightly_engine import run_github_engine_benchmark

# Clear pending bets
with db.get_connection() as conn:
    conn.cursor().execute("DELETE FROM virtual_bets WHERE status = 'PENDING'")
    conn.commit()

# Run benchmark
run_github_engine_benchmark()
