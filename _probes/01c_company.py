
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, extract_records

c = CrustClient(verbose=False)
OUT = Path(__file__).resolve().parent.parent / "out"

CANDIDATES = [
    "funding.last_round_type", "funding_round_type", "funding.last_funding_round_date",
    "funding.last_round_date", "funding.last_funding_date", "last_funding_round_date",
    "funding.total_funding", "funding.investors", "funding.num_funding_rounds",
    "funding.last_funding_round_amount", "acquisition_status", "company_name",
    "basic_info.name", "basic_info.industries", "linkedin_industries",
    "basic_info.employee_count_range", "employee_count_range", "city", "state",
    "country", "locations.headquarters", "headcount.linkedin_headcount",
    "headcount.current", "headcount.growth_percent_6_months", "founded_year",
    "basic_info.year_founded", "web_traffic.monthly_visitors", "technographics.top_technologies",
    "basic_info.primary_domain", "company_website_domain", "taxonomy.categories",
]

print("="*72, "\nA) COMPANY SEARCH FILTER FIELDS\n", "="*72, sep="")
ok, bad = [], []
for f in CANDIDATES:
    r = c.call("POST", "/company/search",
               {"filters": {"field": f, "type": "is_not_null", "value": None}, "limit": 1},
               est_credits=0.03, note=f"probe:{f}", raise_on_error=False, use_cache=False)
    if r.get("_error"):
        bad.append(f); print(f"  REJECTED  {f}")
    else:
        tc = r.get("total_count")
        ok.append(f); print(f"  OK        {f:<45} total_count={tc}")

print(f"\nAccepted: {len(ok)}  Rejected: {len(bad)}")

print("\n" + "="*72, "\nB) DOES ENRICH RETURN A FUNDING DATE?\n", "="*72, sep="")
paths = []
for payload in [{"company_domains": ["stripe.com"]},
                {"company_domain": "stripe.com"},
                {"domains": ["stripe.com"]}]:
    r = c.call("POST", "/company/enrich", payload, est_credits=4,
               note="enrich schema probe", raise_on_error=False, use_cache=False)
    if not r.get("_error"):
        recs = extract_records(r) or [r]
        def walk(o, p=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    np = f"{p}.{k}" if p else k
                    if isinstance(v, (dict, list)): walk(v, np)
                    else: paths.append((np, str(v)[:50]))
            elif isinstance(o, list) and o: walk(o[0], f"{p}[0]")
        walk(recs[0])
        break
    else:
        print(f"  payload {list(payload)[0]} -> {json.dumps(r.get('_body'))[:200]}")

if paths:
    print(f"\n  {len(paths)} field paths returned. Date/funding related:")
    for p, v in paths:
        if any(k in p.lower() for k in ("date", "funding", "round", "headcount", "acquisi")):
            print(f"    {p:<58} = {v}")

json.dump({"search_ok": ok, "search_bad": bad,
           "enrich_paths": [p for p, _ in paths]},
          open(OUT / "company_schema.json", "w"), indent=2)
print(c.ledger.report())
