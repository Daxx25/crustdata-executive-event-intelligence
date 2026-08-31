import sys, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, extract_records, first
from crust import config as C

c = CrustClient()
conn = c.conn


def paged(path, conditions, target, note):
    """Degrade the filter on rejection, then page through what works."""
    conds = list(conditions)
    while conds:
        filt = conds[0] if len(conds) == 1 else C.AND(*conds)
        recs, total, err = c.search_paged(path, filt, target, C.PAGE_SIZE, note)
        if err is None:
            print(f"  [{note}] {len(recs)} records with {len(conds)} conditions")
            return recs, total
        print(f"  [{note}] rejected with {len(conds)} conditions, dropping one")
        conds.pop()
    return [], None


print("\n=== COMPANIES: late-stage rounds ===")
companies, co_total = paged("/company/search",
    [C.cond(C.CO_ROUND_TYPE, "in", C.LATE_ROUNDS)], C.CO_TARGET, "late_stage_cos")

for co in companies:
    cid = str(first(co, "company_id", "crustdata_company_id", "id", default=""))
    name = first(co, "basic_info.name", "name", default="")
    if not cid or not name:
        continue
    conn.execute("INSERT OR REPLACE INTO companies VALUES (?,?,?,?,?,?,?)",
                 (cid, name, first(co, "basic_info.primary_domain", "domain", default=""),
                  json.dumps(co),
                  first(co, "funding.last_round_type", "last_round_type", default=""),
                  "", time.time()))
conn.commit()
names = [r[0] for r in conn.execute(
    "SELECT name FROM companies WHERE name != '' LIMIT ?", (C.COMPANY_NAME_CAP,))]
print(f"  stored {len(names)} company names for expansion")

print("\n=== PEOPLE: execs at those companies ===")
people, p_total = paged("/person/search", [
    C.cond(C.P_COMPANY, "in", names),
    C.cond(C.P_DEPT, "in", C.EXEC_DEPT),
    C.cond(C.P_CITY, "in", C.TARGET_CITIES),
], C.EXEC_TARGET, "execs_at_funded")

print("\n=== PEOPLE: recent job changers (highest-value trigger) ===")
movers, m_total = paged("/person/search", [
    C.cond(C.P_JOBCHANGE, "=", True),
    C.cond(C.P_DEPT, "in", C.EXEC_DEPT),
    C.cond(C.P_CITY, "in", C.TARGET_CITIES),
], C.MOVER_TARGET, "recent_movers")

mover_keys = {id(x) for x in movers}
mover_ids = set()
for p in people + movers:
    pid = str(first(p, "crustdata_person_id", "person_id", "id", default=""))
    url = first(p, "professional_network_profile_url", "linkedin_profile_url",
                "basic_profile.professional_network_profile_url",
                "basic_profile.linkedin_profile_url", default="")
    pid = pid or url
    if not pid:
        continue
    if id(p) in mover_keys:
        mover_ids.add(pid)
    conn.execute("INSERT OR REPLACE INTO people VALUES (?,?,?,?,?,?,?,?,?)",
                 (pid, first(p, "basic_profile.name", "name", default=""),
                  first(p, "experience.employment_details.current.0.title",
                        "basic_profile.current_title",
                        "basic_profile.normalized_title.matched_title", default=""),
                  "", first(p, "experience.employment_details.current.0.company_name",
                            "company_name", default=""),
                  first(p, "basic_profile.location.city",
                        "basic_profile.location.full_location", default=""),
                  url, json.dumps(p), time.time()))
conn.commit()

Path("out").mkdir(exist_ok=True)
json.dump({"company_total": co_total, "exec_total": p_total, "mover_total": m_total,
           "mover_ids": list(mover_ids)}, open("out/signal_meta.json", "w"), indent=2)

print(f"\nStored {conn.execute('SELECT COUNT(*) FROM companies').fetchone()[0]} companies, "
      f"{conn.execute('SELECT COUNT(*) FROM people').fetchone()[0]} people "
      f"({len(mover_ids)} flagged as recent movers)")
print(c.ledger.report())