
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db, CreditLedger
from crust import config as C

conn = init_db()
_l = CreditLedger(conn)
actual = _l.spent(); saved = _l.cached_savings(); spent = _l.cold_cost()
f = json.load(open("out/funnel.json"))
q = max(f.get("qualified",1),1)
cpt = spent/q; dpt = cpt/C.CREDITS_PER_DOLLAR
val = C.AVG_HNW_ACCOUNT*C.ADVISOR_FEE_PCT
tam = f.get("tam_movers",0)

md = f"""# Unit economics

| Metric | Value |
|---|---|
| Cold-run cost (no cache) | {spent:.2f} credits |
| Actually charged this session | {actual:.2f} credits |
| Saved by request cache | {saved:.2f} credits |
| Budget | 850 credits |
| People retrieved | {f.get('raw_people')} |
| Excluded by rules | {f.get('excluded')} |
| Qualified (score >= {C.SCORE_THRESHOLD}) | {q} |
| Credits per qualified target | {cpt:.2f} |
| Cost per qualified target | ${dpt:.3f} |

## Market size, measured not guessed
- Exec-level recent job changers in NY/SF: **{tam:,}**
- Late-stage funded companies: **{f.get('tam_late_stage_companies'):,}**

Both numbers came from `total_count` on `limit=1` searches, which cost 0.03
credits each. Segment sizing before list building is a pricing primitive.

## Why this supports platform pricing
One HNW client at ${C.AVG_HNW_ACCOUNT:,} earns an advisor ~${val:,.0f}/yr at
{C.ADVISOR_FEE_PCT:.0%}. A qualified target costs ${dpt:.3f} to produce:
a ratio of ~{val/max(dpt,0.001):,.0f}:1. Data is a rounding error against the
outcome, which is the argument for embedded platform contracts over seats.

At {cpt:.2f} credits/target, covering the full {tam:,}-person TAM costs
~{tam*cpt:,.0f} credits.

## Cost discipline in the pipeline
- Schema discovered via deliberate 400s: failed requests return 0 results, so they cost 0
- Search at 0.03/result for discovery; enrich reserved for the shortlist
- Disk cache keyed on request body: re-runs cost nothing, and the cache log
  records what each hit would have cost so unit economics stay honest
- Hard reserve floor: client refuses calls that would breach it

## Constraint found, and worked around
Company search accepts only 10 filter fields and none carry a funding date.
Person search accepts 175, including `recently_changed_jobs` and
`current.start_date`. So recency is derived from job-change flags and tenure
rather than event dates. The pipeline is person-first because that is where
the filterable signal actually lives.
"""
Path("out/economics.md").write_text(md, encoding="utf-8")
print(md)