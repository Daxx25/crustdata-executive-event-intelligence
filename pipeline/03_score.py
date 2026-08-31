
import sys, json
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db, first, getpath
from crust import config as C

conn = init_db()
meta = json.load(open("out/signal_meta.json")) if Path("out/signal_meta.json").exists() else {}
movers = set(meta.get("mover_ids", []))
CUR = "experience.employment_details.current.0"

rows = conn.execute("SELECT id,name,title,company_name,location,raw FROM people").fetchall()
if not rows:
    print("No people. Run 02_signal.py first."); raise SystemExit(1)

# --- show what current[0] actually contains, once ---
sample = getpath(json.loads(rows[0][5]), CUR) or {}
print("="*74, "\nKEYS IN current[0]\n", "="*74, sep="")
for k, v in sample.items(): print(f"  {k:<38} = {str(v)[:44]}")

rounds = {n: t for n, t in conn.execute("SELECT name,event_type FROM companies")}


def months_since(s):
    if not s: return None
    s = str(s)[:10]
    for f in ("%Y-%m-%d","%Y/%m/%d","%m/%d/%Y","%Y-%m","%Y"):
        try:
            d = datetime.strptime(s[:len(datetime.now().strftime(f))], f)
            return (datetime.now(timezone.utc) - d.replace(tzinfo=timezone.utc)).days/30.44
        except ValueError: continue
    return None


def s_tenure(m):
    if m is None: return 0.35
    return 1.0 if m>=72 else 0.85 if m>=48 else 0.7 if m>=36 else 0.5 if m>=24 else 0.15

def s_scale(hc):
    try: hc = int(hc or 0)
    except (TypeError, ValueError): hc = 0
    for floor, score in C.HEADCOUNT_SCORE:
        if hc >= floor: return score
    return 0.10

def s_seniority(blob):
    b = blob.lower()
    for k,v in C.SENIORITY_SCORE.items():
        if k in b: return v
    return 0.2


funnel = {"raw_people": len(rows)}
excluded, scored = 0, []

for pid, name, title, cname_db, loc, raw in rows:
    p = json.loads(raw)
    cname = first(p, f"{CUR}.company_name", f"{CUR}.name", default="") or cname_db
    start  = first(p, f"{CUR}.start_date", f"{CUR}.current.start_date")
    yrs    = first(p, f"{CUR}.years_at_company_raw")
    hc     = first(p, f"{CUR}.company_headcount_latest", default=0)
    lvl    = first(p, f"{CUR}.seniority_level",
                   "basic_profile.normalized_title.department", default="")
    title  = title or first(p, f"{CUR}.title", "basic_profile.current_title",
                            "basic_profile.normalized_title.matched_title", default="")

    ten = months_since(start)
    if ten is None and yrs:
        try: ten = float(str(yrs).split()[0]) * 12
        except (ValueError, IndexError): pass

    conn.execute("UPDATE people SET company_name=?, title=? WHERE id=?",
                 (cname, title, pid))

    try: hc_n = int(hc or 0)
    except (TypeError, ValueError): hc_n = 0

    reason = None
    if not title: reason = "no title"
    elif ten is not None and ten < C.MIN_TENURE_MONTHS:
        reason = f"tenure {ten:.0f}mo under {C.MIN_TENURE_MONTHS}mo minimum"
    elif hc_n < C.MIN_COMPANY_HEADCOUNT:
        reason = (f"company headcount {hc_n} under {C.MIN_COMPANY_HEADCOUNT}: "
                  "sub-scale, no meaningful equity event")

    if reason:
        excluded += 1
        conn.execute("INSERT OR REPLACE INTO scores VALUES (?,?,?,?,?)",
                     (pid, 0.0, "{}", 1, reason)); continue

    b = {"transition": 1.0 if pid in movers else 0.0,
         "funded_company": 1.0 if cname in rounds else 0.30,
         "company_scale": s_scale(hc),
         "tenure": s_tenure(ten),
         "seniority": s_seniority(f"{title} {lvl}"),
         "geo_match": 1.0 if any(t.lower() in (loc or "").lower()
                                 for t in C.TARGET_CITIES) else 0.3}
    total = sum(b[k]*C.WEIGHTS[k] for k in C.WEIGHTS)
    conn.execute("INSERT OR REPLACE INTO scores VALUES (?,?,?,?,?)",
                 (pid, total, json.dumps(b), 0, None))
    scored.append((total, name, title, cname, ten, hc, b["transition"]))

conn.commit()
scored.sort(reverse=True)
funnel.update(excluded=excluded, scored=len(scored),
              qualified=sum(1 for s in scored if s[0] >= C.SCORE_THRESHOLD),
              distinct_scores=len({round(s[0],3) for s in scored}),
              tam_movers=meta.get("mover_total"),
              tam_late_stage_companies=meta.get("company_total"))

print("\n"+"="*104, f"\nTOP OPPORTUNITIES - {C.SCORE_NAME}\n", "="*104, sep="")
print(f"{'score':>6} {'mv':>3}  {'name':<20}{'title':<26}{'company':<24}{'ten(mo)':>8}{'hc':>7}")
print("-"*104)
for s,n,t,cn,ten,hc,mv in scored[:25]:
    print(f"{s:>6.3f} {'Y' if mv else '-':>3}  {(n or '')[:19]:<20}{(t or '')[:25]:<26}"
          f"{(cn or '')[:23]:<24}{(ten or 0):>8.0f}{(hc or 0):>7}")

print("\nFUNNEL")
for k,v in funnel.items(): print(f"  {k:<28} {v}")
json.dump(funnel, open("out/funnel.json","w"), indent=2)
print("\nWrote out/funnel.json")