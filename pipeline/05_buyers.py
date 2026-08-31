
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, first
from crust import config as C

c = CrustClient(); conn = c.conn
conn.execute("DELETE FROM buyers")

attempts = [
    [C.cond(C.CO_INDUSTRIES, "in", C.BUYER_INDUSTRIES),
     C.cond("locations.headquarters", "contains", "United States")],
    [C.cond(C.CO_INDUSTRIES, "in", C.BUYER_INDUSTRIES)],
]
recs, total = [], None
for conds in attempts:
    filt = conds[0] if len(conds) == 1 else C.AND(*conds)
    recs, total, err = c.search_paged("/company/search", filt,
                                      C.BUYER_TARGET, C.PAGE_SIZE, "buyers")
    if err is None:
        print(f"  accepted with {len(conds)} conditions -> {len(recs)} "
              f"(total_count={total})")
        break
    print(f"  rejected with {len(conds)} conditions, degrading")

for co in recs:
    cid = str(first(co, "company_id", "crustdata_company_id", "id", default=""))
    if not cid: continue
    hq = str(first(co, "locations.headquarters", "basic_info.hq_city",
                   "location", default=""))[:70]
    hc = first(co, "headcount.linkedin_headcount", "basic_info.employee_count_range",
               "employee_count_range", default="")
    try: n = int(str(hc).split("-")[-1].replace("+", "").strip())
    except ValueError: n = 0
    tier = "T1_platform" if n >= 200 else "T2_large_RIA" if n >= 50 else "T3_small"
    conn.execute("INSERT OR REPLACE INTO buyers VALUES (?,?,?,?,?,?,?)",
                 (cid, first(co, "basic_info.name", "name", default=""),
                  first(co, "basic_info.primary_domain", "domain", default=""),
                  hq, n, tier, json.dumps(co)))
conn.commit()

print(f"\n{'tier':<16}{'count':>6}")
for t, n in conn.execute("SELECT tier,COUNT(*) FROM buyers GROUP BY tier"):
    print(f"{t:<16}{n:>6}")
print("\nLargest accounts:")
for nm, hq, tier in conn.execute(
        "SELECT name,hq,tier FROM buyers ORDER BY headcount DESC LIMIT 10"):
    print(f"  {nm[:32]:<34}{hq[:32]:<34}{tier}")
print(c.ledger.report())