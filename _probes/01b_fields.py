
import sys, json, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient

c = CrustClient(verbose=False)
OUT = Path(__file__).resolve().parent.parent / "out"
OUT.mkdir(exist_ok=True)
schema = {}


def harvest(scope, path, payload):
    """Trigger a bad-field 400 and parse the full field list out of it."""
    r = c.call("POST", path, payload, raise_on_error=False, use_cache=False)
    body = r.get("_body", r)
    msg = json.dumps(body)
    fields = set()
    # Form 1: "Valid fields: a, b, c"
    m = re.search(r"(?:Valid|Supported) fields:\s*(.+?)(?:\"|$)", msg)
    if m:
        chunk = m.group(1)
        fields |= {f.strip().strip("'\"[]") for f in chunk.split(",")}
    fields = sorted(f for f in fields if f and " " not in f and len(f) < 90)
    schema[scope] = fields
    print(f"\n{'='*72}\n{scope.upper()}  ({len(fields)} fields)\n{'='*72}")
    for f in fields:
        print(f"  {f}")
    return fields


BAD = {"field": "zzz_not_a_real_field", "type": "=", "value": "x"}
harvest("company_search", "/company/search", {"filters": BAD, "limit": 1})
harvest("person_search", "/person/search", {"filters": BAD, "limit": 1})
harvest("job_search", "/job/search", {"filters": BAD, "limit": 1})
harvest("company_autocomplete", "/company/search/autocomplete",
        {"field": "zzz_not_a_real_field", "query": "x"})
harvest("person_autocomplete", "/person/search/autocomplete",
        {"field": "zzz_not_a_real_field", "query": "x"})

(OUT / "schema.json").write_text(json.dumps(schema, indent=2))

# ---- What we care about most: funding date, round type, title, headcount ----
print(f"\n\n{'='*72}\nFIELDS MATCHING OUR SIGNAL\n{'='*72}")
for scope, fields in schema.items():
    for kw in ("funding", "round", "date", "headcount", "employee",
               "title", "tenure", "employer", "acquisition"):
        hits = [f for f in fields if kw in f.lower()]
        if hits:
            print(f"  [{scope}] {kw:<12} -> {', '.join(hits[:8])}")

# ---- Autocomplete on CORRECT fields (free), for real document counts ----
print(f"\n\n{'='*72}\nAUTOCOMPLETE ON REAL FIELDS (free)\n{'='*72}")
TRY = [
    ("/company/search/autocomplete", "basic_info.industries", "financial"),
    ("/company/search/autocomplete", "basic_info.industries", "investment management"),
    ("/company/search/autocomplete", "linkedin_industries", "financial services"),
    ("/company/search/autocomplete", "funding.last_round_type", "series"),
    ("/company/search/autocomplete", "funding_round_type", "acquisition"),
    ("/company/search/autocomplete", "basic_info.employee_count_range", "51"),
    ("/company/search/autocomplete", "city", "New York"),
    ("/person/search/autocomplete", "basic_profile.normalized_title.matched_title", "founder"),
    ("/person/search/autocomplete", "basic_profile.normalized_title.department", "executive"),
    ("/person/search/autocomplete", "basic_profile.location.city", "New York"),
]
for path, field, q in TRY:
    r = c.call("POST", path, {"field": field, "query": q},
               raise_on_error=False, use_cache=False)
    print(f"\n--- {field} ~ '{q}'")
    print(json.dumps(r.get("_body", r), indent=2)[:900])

# ---- Free-ish TAM sizing: limit=1 returns total_count for 0.03 credits ----
print(f"\n\n{'='*72}\nSEGMENT SIZING (0.03 credits each)\n{'='*72}")
SIZE = [
    ("all series B", {"field": "funding.last_round_type", "type": "=", "value": "series_b"}),
    ("acquired cos", {"field": "funding.acquisition_status", "type": "is_not_null", "value": None}),
]
for label, filt in SIZE:
    r = c.call("POST", "/company/search", {"filters": filt, "limit": 1},
               est_credits=0.03, note=f"size:{label}", raise_on_error=False)
    b = r.get("_body", r)
    print(f"  {label:<20} total_count = {b.get('total_count') if isinstance(b,dict) else b}")

print(c.ledger.report())
print(f"Schema saved -> {OUT/'schema.json'}")
