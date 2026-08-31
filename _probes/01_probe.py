
import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, extract_records
from crust import config as C

c = CrustClient(verbose=False)
findings = {}


def probe(label, method, path, payload=None):
    print(f"\n{'='*70}\n{label}\n{'-'*70}")
    r = c.call(method, path, payload, raise_on_error=False, use_cache=False)
    if r.get("_error"):
        print(f"STATUS {r['_status']}")
        print(json.dumps(r["_body"], indent=2)[:1200])
        return None
    print(json.dumps(r, indent=2)[:2000])
    return r


# ---------------------------------------------------------------- A. account
print("\n\n########## A. ACCOUNT STATE ##########")
for p in ["/permissions", "/account/permissions", "/user/permissions"]:
    res = probe(f"PERMISSIONS via {p}", "GET", p)
    if res:
        findings["permissions_path"] = p
        break

for p in ["/credits", "/account/credits", "/credit/balance"]:
    res = probe(f"CREDIT BALANCE via {p}", "GET", p)
    if res:
        findings["credits_path"] = p
        break

# ------------------------------------------------------------ B. sanity call
print("\n\n########## B. SANITY (known-good from docs) ##########")
sanity = probe("COMPANY SEARCH by name", "POST", "/company/search", {
    "filters": {"field": "basic_info.name", "type": "=", "value": "Crustdata"},
    "limit": 1,
})
if sanity:
    recs = extract_records(sanity)
    if recs:
        print("\n--- AVAILABLE FIELD PATHS ON A COMPANY RECORD ---")
        def walk(o, prefix=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    p = f"{prefix}.{k}" if prefix else k
                    if isinstance(v, (dict, list)):
                        walk(v, p)
                    else:
                        print(f"  {p} = {str(v)[:60]}")
            elif isinstance(o, list) and o:
                walk(o[0], f"{prefix}[0]")
        walk(recs[0])

# --------------------------------------------------- C. autocomplete (FREE)
print("\n\n########## C. AUTOCOMPLETE - free, gives document counts ##########")
AC_TRIES = [
    ("/company/search/autocomplete", {"field": "basic_info.industry", "query": "financial"}),
    ("/company/search/autocomplete", {"field": "basic_info.industry", "query": "investment"}),
    ("/company/search/autocomplete", {"field": "basic_info.hq_country", "query": "United States"}),
    ("/person/search/autocomplete", {"field": "title", "query": "founder"}),
    ("/person/search/autocomplete", {"field": "title", "query": "chief executive"}),
]
for path, payload in AC_TRIES:
    probe(f"AUTOCOMPLETE {path} {payload}", "POST", path, payload)

# ------------------------------------------- D. compound filter syntax test
# Searches returning 0 results cost 0 credits, and limit=1 caps cost at 0.03.
print("\n\n########## D. COMPOUND FILTER SYNTAX ##########")
c1 = C.cond("basic_info.name", "=", "Crustdata")
c2 = C.cond("headcount.linkedin_headcount", ">", 1)

for name, builder in [("SHAPE A (op/conditions)", C.AND_v1),
                      ("SHAPE B (type/filters)", C.AND_v2)]:
    res = probe(name, "POST", "/company/search",
                {"filters": builder(c1, c2), "limit": 1})
    if res:
        findings["compound_shape"] = name
        print(f"\n>>> USE {name} IN config.py <<<")
        break

# ------------------------------------------------------- E. person + job shape
print("\n\n########## E. PERSON / JOB SEARCH SHAPE ##########")
p = probe("PERSON SEARCH", "POST", "/person/search", {
    "filters": {"field": "title", "type": "=", "value": "Founder"}, "limit": 2})
if p:
    recs = extract_records(p)
    if recs:
        print("\n--- PERSON RECORD KEYS ---")
        print(json.dumps(recs[0], indent=2)[:2500])

probe("JOB SEARCH", "POST", "/job/search", {
    "filters": {"field": "title", "type": "=", "value": "Software Engineer"},
    "limit": 2})

# --------------------------------------------------------------------- done
print(c.ledger.report())
(Path(__file__).resolve().parent.parent / "out" / "probe_findings.json").write_text(
    json.dumps(findings, indent=2))
print("Findings ->", findings)
print("\nNEXT: edit crust/config.py with the field names that actually appeared above.")
