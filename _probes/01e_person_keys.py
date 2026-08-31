
import sys, json, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db

conn = init_db()
rows = conn.execute("SELECT raw FROM people LIMIT 40").fetchall()
if not rows: sys.exit("No people stored.")

paths = collections.Counter(); samples = {}
def walk(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            np = f"{p}.{k}" if p else k
            if isinstance(v, (dict, list)): walk(v, np)
            else:
                paths[np] += 1
                if v not in (None, "", []) and np not in samples:
                    samples[np] = str(v)[:70]
    elif isinstance(o, list) and o:
        walk(o[0], f"{p}.0")

for (raw,) in rows: walk(json.loads(raw))

print("="*100, f"\nALL {len(paths)} FIELD PATHS ON A PERSON RECORD\n", "="*100, sep="")
for p, n in sorted(paths.items()):
    print(f"  {p:<62} [{n}/{len(rows)}] {samples.get(p,'')}")

print("\n" + "="*100, "\nANYTHING URL-LIKE (person enrich needs professional_network_profile_urls)\n", "="*100, sep="")
hits = [(p, samples.get(p,"")) for p in paths
        if any(k in p.lower() for k in ("url","link","permalink","handle","profile"))]
for p, v in hits: print(f"  {p:<62} {v}")
if not hits: print("  NONE - the search response carries no person profile URL.")
