
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db, CACHE_DIR

hard = "--hard" in sys.argv
conn = init_db()
for t in ("companies", "people", "scores", "enriched", "buyers", "messages"):
    conn.execute(f"DELETE FROM {t}")
if hard:
    conn.execute("DELETE FROM credit_log")
    conn.execute("DELETE FROM cache_log")
conn.commit()

out = Path("out")
if out.exists():
    for f in out.iterdir():
        f.unlink() if f.is_file() else shutil.rmtree(f)
out.mkdir(exist_ok=True)

if hard:
    n = 0
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink(); n += 1
    print(f"HARD RESET. Ledger cleared, {n} cached responses deleted.")
    print("The next run pays full price and the ledger will be exact.")
else:
    led = conn.execute("SELECT COUNT(*),COALESCE(SUM(credits),0) FROM credit_log").fetchone()
    cch = conn.execute("SELECT COUNT(*),COALESCE(SUM(est_credits),0) FROM cache_log").fetchone()
    print(f"Soft reset. Ledger kept: {led[0]} calls, {led[1]:.2f} credits.")
    print(f"Cache kept: {cch[0]} hits, {cch[1]:.2f} credits saved.")