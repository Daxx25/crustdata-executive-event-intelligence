
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import CrustClient, extract_records, first
from crust import config as C

c = CrustClient(); conn = c.conn
rows = conn.execute("""
    SELECT p.id,p.name,p.profile_url,p.raw,s.score
    FROM people p JOIN scores s ON s.person_id=p.id
    WHERE s.excluded=0 ORDER BY s.score DESC LIMIT ?""", (C.ENRICH_TOP_N,)).fetchall()
if not rows:
    sys.exit("No scored people. Run 03_score.py first.")

# Backfill profile URLs from stored raw JSON. Discovered via 01e_person_keys:
# social_handles.professional_network_identifier.profile_url
URL_PATH = "social_handles.professional_network_identifier.profile_url"
urls = []
for pid, nm, url, raw, sc in rows:
    p = json.loads(raw)
    u = url or first(p, URL_PATH, "professional_network_profile_url",
                     "linkedin_profile_url", default="")
    if u:
        urls.append(u)
        conn.execute("UPDATE people SET profile_url=? WHERE id=?", (u, pid))
conn.commit()
print(f"Top {len(rows)} scored, {len(urls)} profile URLs resolved")
if not urls:
    sys.exit("No profile URLs found; enrichment needs them.")

# API states: exactly one of professional_network_profile_urls or business_emails
variants = [{"professional_network_profile_urls": urls[:25]}]

resp = None
for v in variants:
    k = list(v)[0]
    r = c.post("/person/enrich", v, est_credits=len(list(v.values())[0]) * 2,
               note=f"enrich via {k}", raise_on_error=False)
    if not (isinstance(r, dict) and r.get("_error")):
        print(f"  accepted identifier: {k}")
        resp = r; break
    print(f"  {k} rejected: {json.dumps(r.get('_body'))[:200]}")

if resp is None:
    print("\nNo identifier accepted. Skipping enrichment; the pipeline does not depend on it.")
    print(c.ledger.report()); sys.exit(0)

recs = resp if isinstance(resp, list) else extract_records(resp)
print(f"-> {len(recs)} enriched")
n_email = 0
for r in recs:
    pid = str(first(r, "crustdata_person_id", "person_id", "id", default="")) or \
          first(r, "professional_network_profile_url", "profile_url", default="")
    email = first(r, "contact.business_emails.0.email", "contact.business_emails.0",
                  "business_emails.0", "business_email", default="")
    if email: n_email += 1
    conn.execute("INSERT OR REPLACE INTO enriched VALUES (?,?,?)",
                 (pid, str(email), json.dumps(r)))
conn.commit()
print(f"  {n_email} business emails found")
print(c.ledger.report())