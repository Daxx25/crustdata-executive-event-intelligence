
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, first
from crust import config as C

c = CrustClient(); conn = c.conn
conn.execute("DELETE FROM prospects")

attempts = [
    [C.cond(C.P_CUR_INDUSTRY, "in", C.WEALTH_INDUSTRIES),
     C.cond(C.P_CUR_SENIOR, "in", C.BUYER_SENIORITY),
     C.cond(C.P_CITY, "in", C.TARGET_CITIES)],
    [C.cond(C.P_CUR_INDUSTRY, "in", C.WEALTH_INDUSTRIES),
     C.cond(C.P_DEPT, "in", C.EXEC_DEPT),
     C.cond(C.P_CITY, "in", C.TARGET_CITIES)],
    [C.cond(C.P_CUR_INDUSTRY, "in", C.WEALTH_INDUSTRIES),
     C.cond(C.P_CITY, "in", C.TARGET_CITIES)],
]

recs, total = [], None
for conds in attempts:
    filt = conds[0] if len(conds) == 1 else C.AND(*conds)
    recs, total, err = c.search_paged("/person/search", filt,
                                      C.PROSPECT_TARGET, C.PAGE_SIZE, "prospects")
    if err is None:
        print(f"  accepted with {len(conds)} conditions -> {len(recs)} "
              f"(market total_count={total})")
        break
    print(f"  rejected with {len(conds)} conditions, degrading")

CUR = "experience.employment_details.current.0"
URL = "social_handles.professional_network_identifier.profile_url"

SENIORITY_W = {"cxo": 1.0, "founder": 1.0, "owner": 0.95, "partner": 0.9,
               "director": 0.7, "vp": 0.65, "manager": 0.4}
DEPT_W = {"executive leadership": 1.0, "business development": 0.9,
          "sales": 0.85, "finance": 0.6, "operations": 0.5}

kept = dropped = 0
for p in recs:
    pid = str(first(p, "crustdata_person_id", "person_id", default="")) or \
          first(p, URL, default="")
    if not pid: continue
    hc = first(p, f"{CUR}.company_headcount_latest", default=0)
    try: hc = int(hc or 0)
    except (TypeError, ValueError): hc = 0
    firm = first(p, f"{CUR}.name", f"{CUR}.company_name", default="")

    # right-sized: a real advisory firm, not a mega-insurer, not a solo shop
    if not (C.BUYER_HC_MIN <= hc <= C.BUYER_HC_MAX) or not firm:
        dropped += 1; continue

    sen = str(first(p, f"{CUR}.seniority_level", default="")).lower()
    dep = str(first(p, "basic_profile.normalized_title.department", default="")).lower()
    s_sen = next((v for k, v in SENIORITY_W.items() if k in sen), 0.3)
    s_dep = next((v for k, v in DEPT_W.items() if k in dep), 0.4)
    s_size = 1.0 if 50 <= hc <= 800 else 0.7      # sweet spot for a data contract
    score = round(0.45 * s_sen + 0.35 * s_dep + 0.20 * s_size, 3)

    conn.execute("INSERT OR REPLACE INTO prospects VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (pid, first(p, "basic_profile.name", default=""),
                  first(p, f"{CUR}.title", "basic_profile.current_title", default=""),
                  first(p, f"{CUR}.seniority_level", default=""),
                  firm, hc,
                  str(first(p, f"{CUR}.company_professional_network_industry", default="")),
                  first(p, "basic_profile.location.city", default=""),
                  first(p, URL, default=""), score, json.dumps(p)))
    kept += 1
conn.commit()

print(f"\nKept {kept}, dropped {dropped} (outside {C.BUYER_HC_MIN}-{C.BUYER_HC_MAX} headcount)")
print(f"\n{'score':>6}  {'name':<24}{'title':<32}{'firm':<26}{'hc':>7}")
print("-" * 100)
for r in conn.execute("SELECT score,name,title,firm,firm_headcount FROM prospects "
                      "ORDER BY score DESC, firm_headcount DESC LIMIT 20"):
    print(f"{r[0]:>6.3f}  {(r[1] or '')[:23]:<24}{(r[2] or '')[:31]:<32}"
          f"{(r[3] or '')[:25]:<26}{r[4]:>7}")

json.dump({"prospect_market_total": total, "prospects_kept": kept},
          open("out/prospect_meta.json", "w"), indent=2)
print(c.ledger.report())
