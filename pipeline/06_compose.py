
import sys, os, json, time, requests
import re as _re0
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db, CreditLedger
from crust import config as C
from dotenv import load_dotenv
load_dotenv()

KEY = os.environ.get("GROQ_API_KEY") or sys.exit("Set GROQ_API_KEY in .env")
URL = "https://api.groq.com/openai/v1/chat/completions"
MODELS = ["qwen/qwen3.8-27b", "qwen/qwen3.6-27b",
          "openai/gpt-oss-120b", "openai/gpt-oss-20b"]

print(f"[compose] model order: {MODELS}")

conn = init_db()
F = json.load(open("out/funnel.json")) if Path("out/funnel.json").exists() else {}
RETRIEVED = F.get("raw_people", 0); QUALIFIED = F.get("qualified", 0)
EXCLUDED  = F.get("excluded", 0);   TAM = F.get("tam_movers", 0)
_led = CreditLedger(conn)
COST_PER = (_led.cold_cost() / max(QUALIFIED, 1)) / C.CREDITS_PER_DOLLAR * 100

targets = conn.execute("""
    SELECT p.name,p.title,p.company_name,p.location,s.score,s.breakdown
    FROM people p JOIN scores s ON s.person_id=p.id
    WHERE s.excluded=0 AND p.company_name!='' AND p.name!=''
    ORDER BY s.score DESC LIMIT 40""").fetchall()
buyers = conn.execute("""
    SELECT id,name,hq,headcount,tier FROM buyers
    WHERE tier IN ('T1_platform','T2_large_RIA')
    ORDER BY headcount DESC LIMIT 3""").fetchall()
if not buyers or not targets:
    sys.exit("Need buyers and scored targets. Run 02/03/05 first.")

SYSTEM = """You are a founder-led salesperson writing to one specific person. You did
the research yourself and you are showing your work, not pitching.

HARD BANS. Using any of these fails the task:
"I hope this finds you well", "reach out", "leverage", "solution", "cutting-edge",
"seamlessly", "in today's landscape", "I wanted to", "circle back", "touch base",
"game-changer", "unlock", "empower", "revolutionize", any exclamation mark,
any em-dash, any sentence starting with "As a" or "With over".

RULES:
- Open with the finding, not with yourself. First sentence contains a real name or number.
- 70-110 words. Short sentences. Contractions. Write how you'd talk.
- Name exactly two people from the sample and say something specific about each
  (tenure length, role, company). Invent nothing beyond what's given.
- State the honest limitation in one short clause.
- Close with a low-friction ask. Not "15-minute call to discuss synergies".
  Offer to send the full list, or ask one real question.
- No signature block, no name at the end.
- Exactly one space between every word. Never run two words together.

NUMBERS - ABSOLUTE RULE:
You may ONLY use numbers that appear in the FACTS block. Do not invent, estimate,
round differently, or extrapolate any figure. Do not invent counts for a city,
region, or segment that is not in FACTS. If you want to say something
quantitative and the number is not in FACTS, say it qualitatively instead.
A single invented number fails the task.

CAPABILITIES - ABSOLUTE RULE:
Do not offer, promise, or hint at anything not described in the user message.
No "I can layer in", no extra data sources, no dashboards, no integrations, no
other regions. You can offer exactly one thing: the full list of qualified
people already produced. Offering a capability that was not stated fails the task.

FOLLOW-UP: 40-60 words, sent 4 days later.
- It may NOT assert any new fact about a named person. No board seats, no
  investment interests, no motives, nothing not in the sample. Inventing a
  biographical detail fails the task.
- It may only reframe what was already said, or ask a question.
- Never says "just following up" or "bumping this".

Return ONLY raw JSON, no markdown fences:
{"subject":"...","body":"...","followup_subject":"...","followup_body":"..."}"""

ANGLES = [
    "Lead with the single longest-tenured person in the sample and what that implies about their equity.",
    "Lead with the size of the qualified pool and what it cost to produce.",
    "Lead with the timing problem: by the time this reaches a quarterly database, the money is placed.",
    "Lead with one specific person and the gap between their move and when an advisor would normally hear.",
]
BAN = ["hope this finds you well","reach out","leverage","seamlessly","circle back",
       "touch base","game-changer","cutting-edge","in today's","!","—"]

_model = {"name": None}


def gen(prompt):
    """Try each model; retry on 429 with backoff. Remembers what worked."""
    order = ([_model["name"]] if _model["name"] else []) + \
            [m for m in MODELS if m != _model["name"]]
    for m in order:
      for use_json_mode in (True, False):
        payload = {"model": m, "temperature": 0.85, "max_tokens": 1400,
                   "messages": [{"role": "system", "content": SYSTEM},
                                {"role": "user", "content": prompt}]}
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}
        for attempt in range(4):
            r = requests.post(URL, timeout=120, json=payload,
                              headers={"Authorization": f"Bearer {KEY}",
                                       "Content-Type": "application/json"})
            if r.status_code == 429:
                wait = int(r.headers.get("retry-after", 0)) or 15 * (attempt + 1)
                print(f"  [429 on {m}] waiting {wait}s")
                time.sleep(wait); continue
            if r.status_code == 200:
                if _model["name"] != m:
                    mode = "json mode" if use_json_mode else "plain mode"
                    print(f"  [using model: {m} ({mode})]"); _model["name"] = m
                try:
                    return r.json()["choices"][0]["message"]["content"]
                except (KeyError, IndexError):
                    print(f"  [parse] {json.dumps(r.json())[:300]}"); return None
            print(f"  [groq {r.status_code} on {m}] {r.text[:150]}")
            break
        if r.status_code == 404:
            break          # model absent, no point retrying without json mode
    return None


for idx, (bid, bname, bhq, bhc, tier) in enumerate(buyers):
    if idx: time.sleep(3)
    city = (bhq or "").split(",")[0].strip()
    local = [t for t in targets if city and t[3] and city.lower() in t[3].lower()]
    pool = local or targets[:8]
    sample = []
    for t in pool[:6]:
        bd = json.loads(t[5]) if t[5] else {}
        sample.append({"name": t[0], "title": t[1], "company": t[2], "city": t[3],
                       "tenure_signal": "long" if bd.get("tenure", 0) >= 0.7 else "moderate",
                       "recently_moved": bool(bd.get("job_change"))})

    prompt = f"""Recipient: {bname}, HQ {bhq}, roughly {bhc} employees, tier {tier}.
They serve high-net-worth clients.

What I built: a pipeline over Crustdata's person index that finds executives who
recently changed jobs after long tenures at late-stage funded companies. Long
tenure plus a late round means real equity. A move right after means it probably
just converted to cash.

FACTS - the ONLY numbers you may use. Use each with the exact meaning given:
- "{QUALIFIED}" = the total number of qualified executives I can send them.
  This is the ONLY number you may attach to an offer to send a list.
- "{RETRIEVED}" = people pulled from the index before filtering
- "{EXCLUDED}" = people removed by my scoring rules
- "{TAM}" = exec-level recent job changers across New York and San Francisco,
  the size of the whole market, not of this list
- "{COST_PER:.1f} cents" = data cost per qualified person
Never subtract these from each other. Never say "the other N".

Honest limitation to state in one short clause: the job-change flag carries no
timestamp, so I know someone moved recently but not the exact date.

Live sample (the only people you may name):
{json.dumps(sample, indent=2)}

ANGLE FOR THIS EMAIL: {ANGLES[idx % len(ANGLES)]}

Write the email and the follow-up."""

    out = None
    for _try in range(2):
        txt = gen(prompt)
        if not txt: break
        _t = _re0.sub(r"<think>.*?</think>", "", txt, flags=_re0.S)
        _t = _t.replace("```json", "").replace("```", "").strip()
        if "{" in _t and "}" in _t:
            _t = _t[_t.index("{"): _t.rindex("}") + 1]
        try: cand = json.loads(_t)
        except json.JSONDecodeError:
            print(f"  [retry {bname}: bad json]"); continue
        if len(cand.get("body","").split()) < 55:
            print(f"  [retry {bname}: body too short]"); continue
        if len(cand.get("followup_body","").split()) < 25:
            print(f"  [retry {bname}: followup missing]"); continue
        out = cand; break
    if not out:
        print(f"  [skipped {bname}]"); continue
    GLUED = ("for|than|that|with|from|your|their|there|they|profiles|profile"
             "|data|today|moving|enough|know|want|send|timing")
    for k in ("body", "followup_body", "subject", "followup_subject"):
        v = out.get(k, "")
        v = _re0.sub(r'([.,;:])([A-Za-z])', r'\1 \2', v)          # "date.Want"
        v = _re0.sub(rf'\b([a-z]{{4,}})({GLUED})\b', r'\1 \2', v)  # "morethan"
        v = _re0.sub(r'\s{2,}', ' ', v)
        v = v.replace('\u2011','-').replace('\u2013','-').replace('\u2014','-')
        v = v.replace('\u2019', "'")
        out[k] = v.strip()

    scan = (out.get("body","") + " " + out.get("followup_body","")).lower()
    for x in sample:
        scan = scan.replace(str(x["company"]).lower()," ").replace(str(x["name"]).lower()," ")
    flags = [b for b in BAN if b in scan]
    wc = len(out.get("body","").split())

    conn.execute("INSERT OR REPLACE INTO messages VALUES (?,?,?,?)",
                 (bid, out.get("subject",""),
                  out.get("body","") + "\n\n--- FOLLOW-UP (day 4) ---\n" +
                  out.get("followup_subject","") + "\n" + out.get("followup_body",""),
                  json.dumps(sample)))

    print("\n" + "="*76)
    print(f"TO: {bname}  [{tier}]  {bhq}")
    print(f"{wc} words | banned phrases: {flags or 'none'}")
    print("="*76)
    print(f"SUBJECT: {out.get('subject','')}\n")
    print(out.get("body",""))
    print(f"\n--- FOLLOW-UP, day 4 ---\nSUBJECT: {out.get('followup_subject','')}\n")
    print(out.get("followup_body",""))

conn.commit()
print("\n\nAll drafts in the 'messages' table. Nothing sent automatically.")