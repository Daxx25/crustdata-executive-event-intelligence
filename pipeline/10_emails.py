
import sys, os, json, time, requests
import re as _re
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

conn = init_db()
F = json.load(open("out/funnel.json"))
RETRIEVED, EXCLUDED = F.get("raw_people", 0), F.get("excluded", 0)
QUALIFIED, TAM = F.get("qualified", 0), F.get("tam_movers", 0)
COST_PER = (CreditLedger(conn).cold_cost() / max(QUALIFIED, 1)) / C.CREDITS_PER_DOLLAR * 100

targets = conn.execute("""
    SELECT p.name,p.title,p.company_name,p.location,s.score,s.breakdown,p.raw
    FROM people p JOIN scores s ON s.person_id=p.id
    WHERE s.excluded=0 AND p.company_name!='' AND p.name!=''
    ORDER BY s.score DESC""").fetchall()
prospects = conn.execute("""
    SELECT id,name,title,firm,firm_headcount,city,profile_url,score
    FROM prospects ORDER BY score DESC, firm_headcount DESC LIMIT ?""",
    (C.EMAILS_TO_WRITE,)).fetchall()
if not prospects: sys.exit("No prospects. Run 09_prospects.py first.")
if not targets:   sys.exit("No scored targets. Run 03_score.py first.")

SYSTEM = """You write one short email to a senior leader at a wealth or investment
firm. You are proposing a POTENTIAL NEW ACQUISITION CHANNEL, not selling a list.

WHAT YOU ARE ACTUALLY PITCHING (get this right or the email fails):
Their existing acquisition is paid, organic and referral: people who already
know them. You tested whether a career-transition signal can surface people who
have a timely reason to review their finances but who those channels never
reach. The individual you name is the proof of concept. The channel is the pitch.

STRUCTURE, in this order:
1. What you tested, in one sentence. Start with "I tested whether..." or similar.
   Do NOT open with an executive's name.
2. The hypothesis in one or two sentences: a major career transition is a natural
   point to review compensation, equity, taxes and retirement planning. It does
   not indicate liquidity by itself; it creates a timely reason to engage.
3. The scale you found, with the number of qualified executives in their metro.
4. ONE named executive as a single short worked example. One sentence maximum.
5. Why it plausibly fits a firm of their type. Say "firms like yours" or refer to
   their category. NEVER invent a fact about their company, product or marketing.
6. Close by asking whether a signal like this would be useful for prioritising
   conversations, and offer to show one worked example and how it was built.

HARD BANS (any one fails the task): "I hope this finds you well", "reach out",
"leverage", "solution", "cutting-edge", "seamlessly", "in today's landscape",
"I wanted to", "circle back", "touch base", "game-changer", "unlock", "empower",
"revolutionize", exclamation marks, em-dashes, "As a", "With over".

CLAIM DISCIPLINE - critical:
- Never say anyone is liquid, wealthy, or holds cash. You do not know that.
- Never infer a named person's financial behaviour, priorities or personality.
- Never claim a delivery speed such as "within 7 days". The flag has no timestamp.
- Never invent anything about the recipient's company, clients or strategy.
- State plainly, in one short clause, that the flag has no timestamp.

NUMBERS: use ONLY figures from the FACTS block, with the exact meaning given.
Never invent, extrapolate or subtract them. Never write "the other N".
CAPABILITIES: offer only one worked example from the analysis already run.

STYLE: 90-130 words. Short sentences. Contractions. Talk like a person who did
the work. Start with "Hi {first_name}," and no signature block.

FOLLOW-UP: 40-60 words for day 4. It may NOT assert any new fact about any named
person or about the recipient's company. Sharpen the channel argument or ask a
question. Never "just following up".

Return ONLY raw JSON:
{"subject":"...","body":"...","followup_subject":"...","followup_body":"..."}"""

GLUED = ("for|than|that|with|from|your|their|there|they|profiles|profile"
         "|data|today|moving|enough|know|want|send|timing")
BAN = ["hope this finds you well","reach out","leverage","seamlessly","circle back",
       "touch base","game-changer","cutting-edge","in today's","!","—"]
_m = {"n": None}


def gen(prompt):
    order = ([_m["n"]] if _m["n"] else []) + [x for x in MODELS if x != _m["n"]]
    for model in order:
        for json_mode in (True, False):
            body = {"model": model, "temperature": 0.9, "max_tokens": 1400,
                    "messages": [{"role": "system", "content": SYSTEM},
                                 {"role": "user", "content": prompt}]}
            if json_mode: body["response_format"] = {"type": "json_object"}
            for attempt in range(3):
                r = requests.post(URL, timeout=120, json=body,
                                  headers={"Authorization": f"Bearer {KEY}"})
                if r.status_code == 429:
                    w = int(r.headers.get("retry-after", 0)) or 12 * (attempt + 1)
                    print(f"    [429] {w}s"); time.sleep(w); continue
                if r.status_code == 200:
                    if _m["n"] != model:
                        print(f"  [model: {model}]"); _m["n"] = model
                    try: return r.json()["choices"][0]["message"]["content"]
                    except (KeyError, IndexError): return None
                break
            if r.status_code == 404: break
    return None


def clean(v):
    v = _re.sub(r'([.,;:])([A-Za-z])', r'\1 \2', v)
    v = _re.sub(rf'\b([a-z]{{4,}})({GLUED})\b', r'\1 \2', v)
    v = _re.sub(r'\s{2,}', ' ', v)
    return v.replace('\u2011','-').replace('\u2013','-').replace('\u2014','-') \
            .replace('\u2019', "'").strip()


written = skipped = 0
for i, (pid, pname, ptitle, firm, hc, city, purl, pscore) in enumerate(prospects, 1):
    local = [t for t in targets if city and t[3] and city.lower() in t[3].lower()]
    pool = local or targets[:8]
    sample = []
    for t in pool[:5]:
        b = json.loads(t[5]) if t[5] else {}
        sample.append({"name": t[0], "title": t[1], "company": t[2], "city": t[3],
                       "tenure": "long" if b.get("tenure",0) >= 0.7 else "moderate",
                       "company_size": "large" if b.get("company_scale",0) >= 0.8 else "mid"})

    prompt = f"""Recipient: {pname}, {ptitle} at {firm} ({hc} employees, {city}).
Their first name for the greeting: {pname.split()[0] if pname else 'there'}
{firm} is a wealth or investment firm. You know NOTHING else about them, so do
not claim anything about their product, clients, marketing or strategy.

WHAT I TESTED
Whether Crustdata can surface financial-planning prospects that a wealth firm's
existing acquisition channels (paid, organic, referral) would never reach.
The signal: senior executives who recently changed roles after a long tenure at
a substantial employer. A transition like that is a natural moment to review
compensation, equity, taxes and retirement. It is a timing proxy, not proof of
liquidity.

FACTS - the ONLY numbers you may use, with these exact meanings:
- "{len(pool)}" = qualified executives I found in {city or 'their market'}
- "{QUALIFIED}" = total qualified executives across the run
- "{RETRIEVED}" = people pulled from the index before filtering
- "{EXCLUDED}" = people my rules removed
- "{TAM}" = exec-level recent role changers across New York and San Francisco

ONE worked example, chosen from this sample. Name only one in the body:
{json.dumps(sample, indent=2)}

Write the email and the follow-up."""

    txt = None
    for _ in range(2):
        raw = gen(prompt)
        if not raw: break
        t = _re.sub(r"<think>.*?</think>", "", raw, flags=_re.S)
        t = t.replace("```json","").replace("```","").strip()
        if "{" in t and "}" in t: t = t[t.index("{"): t.rindex("}")+1]
        try: cand = json.loads(t)
        except json.JSONDecodeError: continue
        if len(cand.get("body","").split()) < 55: continue
        if len(cand.get("followup_body","").split()) < 25: continue
        txt = cand; break

    if not txt:
        skipped += 1; print(f"  [{i}/{len(prospects)}] skipped {pname}"); continue

    for k in ("subject","body","followup_subject","followup_body"):
        txt[k] = clean(txt.get(k,""))
    scan = (txt["body"] + " " + txt["followup_body"]).lower()
    for x in sample:
        scan = scan.replace(str(x["company"]).lower()," ").replace(str(x["name"]).lower()," ")
    flags = [b for b in BAN if b in scan]

    conn.execute("INSERT OR REPLACE INTO prospect_emails VALUES (?,?,?,?,?,?)",
                 (pid, txt["subject"], txt["body"], txt["followup_subject"],
                  txt["followup_body"], json.dumps([x["name"] for x in sample])))
    conn.commit()
    written += 1
    print(f"  [{i}/{len(prospects)}] {pname} at {firm} "
          f"({len(txt['body'].split())}w, bans: {flags or 'none'})")
    time.sleep(1.2)

print(f"\n{written} emails written, {skipped} skipped.")
print("Preview of the first three:\n")
for s, b, fs, fb, nm, fm in conn.execute("""
        SELECT e.subject,e.body,e.followup_subject,e.followup_body,p.name,p.firm
        FROM prospect_emails e JOIN prospects p ON p.id=e.prospect_id LIMIT 3"""):
    print("="*76); print(f"TO: {nm}, {fm}"); print(f"SUBJECT: {s}\n{b}")
    print(f"\n[day 4] {fs}\n{fb}\n")