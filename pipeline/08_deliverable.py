
import sys, json, sqlite3
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crust.client import init_db
from crust import config as C
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

conn = init_db()
funnel = json.load(open("out/funnel.json"))
wb = Workbook()

NAVY = "1F3352"; LIGHT = "EEF2F7"; AMBER = "FFF4D6"
H = Font(name="Arial", size=10, bold=True, color="FFFFFF")
B = Font(name="Arial", size=10, bold=True)
N = Font(name="Arial", size=10)
S = Font(name="Arial", size=9, italic=True, color="666666")
TITLE = Font(name="Arial", size=14, bold=True, color=NAVY)
FILL = PatternFill("solid", fgColor=NAVY)
ALT = PatternFill("solid", fgColor=LIGHT)
NOTE = PatternFill("solid", fgColor=AMBER)
THIN = Border(bottom=Side(style="thin", color="CCCCCC"))


def header(ws, cols, row=1):
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row, i, c); cell.font = H; cell.fill = FILL
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 26
    ws.freeze_panes = ws.cell(row + 1, 1)


def widths(ws, ws_widths):
    for i, w in enumerate(ws_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def zebra(ws, first, last, ncols):
    for r in range(first, last + 1):
        for c in range(1, ncols + 1):
            cell = ws.cell(r, c)
            cell.font = N; cell.border = THIN
            if r % 2 == 0: cell.fill = ALT

# ============================== 1. SUMMARY ==============================
ws = wb.active; ws.title = "Summary"
ws["A1"] = "Evidence appendix: pipeline output"; ws["A1"].font = TITLE
ws["A2"] = "Executive transition signals for wealth-management prospecting"; ws["A2"].font = S
widths(ws, [46, 20, 62])

rows = [
    ("THE MARKET", "", ""),
    ("Exec-level recent job changers, NY + SF", funnel.get("tam_movers", 0),
     "Measured via total_count on a limit=1 search (0.03 credits)"),
    ("Late-stage funded companies", funnel.get("tam_late_stage_companies", 0),
     "series_c through series_g"),
    ("US wealth/financial buyer accounts found", None, "COUNT of Buyers sheet"),
    ("Named buyer-side contacts", None, "COUNT of Outreach List"),
    ("Personalised emails written", None, "One per contact, each with a day-4 follow-up"),
    ("", "", ""),
    ("THE FUNNEL", "", ""),
    ("People retrieved", funnel.get("raw_people", 0), "Person search, 0.03 credits per result"),
    ("Excluded by rules", funnel.get("excluded", 0), "Tenure and title rules, applied before scoring"),
    ("Scored", funnel.get("scored", 0), ""),
    ("Qualified (score >= %.2f)" % C.SCORE_THRESHOLD, funnel.get("qualified", 0), "Contact-ready"),
    ("Qualification rate", None, "Qualified / retrieved"),
    ("", "", ""),
    ("THE ECONOMICS", "", ""),
    ("Credits spent, entire project", None, "SUM of Credit Ledger"),
    ("Credits per qualified target", None, "Spend / qualified"),
    ("Cost per qualified target (USD)", None, "At %.0f credits per dollar" % C.CREDITS_PER_DOLLAR),
    ("Annual fee from one HNW client", C.AVG_HNW_ACCOUNT * C.ADVISOR_FEE_PCT,
     "$%s account at %.0f%%" % (f"{C.AVG_HNW_ACCOUNT:,}", C.ADVISOR_FEE_PCT * 100)),
    ("Outcome-to-input ratio", None, "One client's annual fee / cost per target"),
    ("Credits to cover the full TAM", None, "TAM x credits per target"),
]
r = 4
for label, val, note in rows:
    ws.cell(r, 1, label)
    ws.cell(r, 1).font = B if (val == "" and note == "") else N
    if val not in (None, ""): ws.cell(r, 2, val)
    ws.cell(r, 3, note).font = S
    r += 1

ws["B7"] = "=COUNTA(Buyers!A2:A2000)"
ws["B8"] = "=COUNTA('Outreach List'!C2:C2000)"
ws["B9"] = "=COUNTA('Outreach List'!I2:I2000)"
ws["B16"] = "=IFERROR(B15/B12,0)"
ws["B19"] = "='Credit Ledger'!C100"
ws["B20"] = "=IFERROR(B19/B15,0)"
ws["B21"] = "=IFERROR(B20/%s,0)" % C.CREDITS_PER_DOLLAR
ws["B23"] = "=IFERROR(B22/B21,0)"
ws["B24"] = "=IFERROR(B5*B20,0)"
for c in ("B5","B6","B7","B8","B9","B12","B13","B14","B15","B24"):
    ws[c].number_format = "#,##0"
ws["B16"].number_format = "0.0%"
ws["B19"].number_format = "#,##0.00"
ws["B20"].number_format = "0.00"
ws["B21"].number_format = "$#,##0.000"
ws["B22"].number_format = "$#,##0"
ws["B23"].number_format = "#,##0"
for c in range(4, r):
    ws.cell(c, 2).font = B

ws.cell(r + 1, 1, "Constraint found and worked around").font = B
ws.cell(r + 2, 1, "Company search accepts 10 filter fields, none carrying a funding date. "
                  "Person search accepts 175, including recently_changed_jobs and current "
                  "role start_date. The pipeline is person-first because that is where the "
                  "filterable signal lives.")
ws.cell(r + 2, 1).font = N
ws.cell(r + 2, 1).alignment = Alignment(wrap_text=True, vertical="top")
ws.merge_cells(start_row=r + 2, start_column=1, end_row=r + 4, end_column=3)
ws.cell(r + 2, 1).fill = NOTE

# ========================== 2. QUALIFIED TARGETS ==========================
ws = wb.create_sheet("Qualified Targets")
cols = ["Rank", "Score", "Name", "Title", "Company", "Location", "Moved",
        "Transition", "Funded co.", "Co. scale", "Tenure", "Seniority", "Geo",
        "Outreach angle", "Recommended action", "Best-fit buyer", "Profile URL"]
header(ws, cols)
widths(ws, [6, 8, 22, 28, 22, 18, 8, 10, 11, 10, 9, 10, 7, 34, 34, 26, 44])

_firms = conn.execute("""SELECT name,city,firm,firm_headcount FROM prospects
                         ORDER BY score DESC""").fetchall()
def match_buyer(loc, scale):
    """Cheapest defensible match: same metro, firm size band fits client size."""
    loc = (loc or "").lower()
    for nm, city, firm, hc in _firms:
        if city and city.lower() in loc:
            if scale >= 0.82 and hc >= 200: return firm
            if scale < 0.82 and hc < 200:  return firm
    return _firms[0][2] if _firms else ""

q = conn.execute("""SELECT s.score,p.name,p.title,p.company_name,p.location,
                           s.breakdown,p.profile_url
                    FROM people p JOIN scores s ON s.person_id=p.id
                    WHERE s.excluded=0 AND s.score >= ?
                    ORDER BY s.score DESC""", (C.SCORE_THRESHOLD,)).fetchall()
r = 2
for i, (sc, nm, ti, cn, lo, bd, url) in enumerate(q, 1):
    b = json.loads(bd) if bd else {}
    scale, ten_s = b.get("company_scale", 0), b.get("tenure", 0)
    if ten_s >= 0.85 and scale >= 0.82:
        angle = "Long tenure, large employer: planning review"
        action = "Prioritise for planning-review outreach"
    elif b.get("funded_company", 0) >= 1.0:
        angle = "Move from a late-stage funded employer"
        action = "Research equity context, then outreach"
    elif ten_s >= 0.7:
        angle = "Multi-year tenure ended: financial reassessment"
        action = "Add to 30-day nurture, monitor next role"
    else:
        angle = "Senior transition, context unclear"
        action = "Research before contact"
    fit = match_buyer(lo, scale)
    ws.append([i, round(sc, 3), nm, ti, cn, lo,
               "Yes" if b.get("transition") else "No",
               b.get("transition", 0), b.get("funded_company", 0), scale, ten_s,
               b.get("seniority", 0), b.get("geo_match", 0),
               angle, action, fit, url])
    r += 1
zebra(ws, 2, r - 1, len(cols))
for row in range(2, r):
    ws.cell(row, 2).number_format = "0.000"
    for c in range(8, 13): ws.cell(row, c).number_format = "0.00"
ws.auto_filter.ref = f"A1:M{r-1}"

# ============================== 3. EXCLUDED ==============================
ws = wb.create_sheet("Excluded")
header(ws, ["Name", "Title", "Company", "Exclusion reason"])
widths(ws, [24, 32, 24, 46])
ex = conn.execute("""SELECT p.name,p.title,p.company_name,s.exclusion_reason
                     FROM people p JOIN scores s ON s.person_id=p.id
                     WHERE s.excluded=1""").fetchall()
for row in ex: ws.append(list(row))
zebra(ws, 2, len(ex) + 1, 4)
ws.cell(len(ex) + 3, 1, "Exclusions run before scoring: cheaper to compute and "
                        "easier to defend to a buyer than a low score.").font = S

# =============================== 4. BUYERS ===============================
ws = wb.create_sheet("Buyers")
header(ws, ["Company", "Size band", "Headcount", "HQ", "Domain",
            "Potential API use case", "Evidence basis"])
widths(ws, [34, 16, 12, 32, 24, 40, 34])
bs = conn.execute("SELECT name,tier,headcount,hq,domain FROM buyers "
                  "ORDER BY headcount DESC").fetchall()
for nm, ti, hc, hq, dm in bs:
    use = ("Embed transition signals into an advisor prospecting queue"
           if ti == "T1_platform" else
           "Weekly transition digest for a small BD team"
           if ti == "T2_large_RIA" else "Manual list, low fit")
    ws.append([nm, ti.replace("T1_platform","Large (200+)")
                     .replace("T2_large_RIA","Mid (50-199)")
                     .replace("T3_small","Small (<50)"),
               hc, hq, dm, use, "Headcount band only. Not verified."])
zebra(ws, 2, len(bs) + 1, 6)
ws.cell(len(bs) + 3, 1, "Size band is the ONLY evidence behind these rows. No claim is made "
                        "that any firm would embed an API. The named, qualified buyers are "
                        "on the Outreach List sheet, sourced through the person index.").font = S
ws.cell(len(bs) + 4, 1, "KNOWN LIMITATION: company search has only 10 filter fields, so "
                        "this list is broad financial services rather than RIAs "
                        "specifically. Fix: find people at wealth firms via the person "
                        "index, where 175 fields are filterable.").font = S
ws.cell(len(bs) + 4, 1).fill = NOTE

# ========================= 5. OUTREACH LIST (the deliverable) ==============
ws = wb.create_sheet("Outreach List")
header(ws, ["#", "Fit", "Contact", "Title", "Firm", "Firm size", "City",
            "LinkedIn", "Subject", "Email", "Follow-up subject", "Follow-up",
            "Proof names used"])
widths(ws, [5, 7, 22, 30, 26, 10, 14, 40, 40, 88, 32, 60, 34])
pr = conn.execute("""
    SELECT p.name,p.title,p.firm,p.firm_headcount,p.city,p.profile_url,p.score,
           e.subject,e.body,e.followup_subject,e.followup_body,e.sample_used
    FROM prospects p JOIN prospect_emails e ON e.prospect_id=p.id
    ORDER BY p.score DESC, p.firm_headcount DESC""").fetchall()
for i, r in enumerate(pr, 1):
    try: names = ", ".join(json.loads(r[11]))
    except (json.JSONDecodeError, TypeError): names = ""
    ws.append([i, round(r[6], 3), r[0], r[1], r[2], r[3], r[4], r[5],
               r[7], r[8], r[9], r[10], names])
for row in range(2, len(pr) + 2):
    for col in (10, 12):
        ws.cell(row, col).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[row].height = 120
zebra(ws, 2, len(pr) + 1, 13)
if pr: ws.auto_filter.ref = f"A1:M{len(pr)+1}"
ws.cell(len(pr) + 3, 1, "Each email embeds real qualified executives from that "
                        "contact's own city. The proof names column shows exactly "
                        "which records were used, so any claim can be traced back "
                        "to a row in Qualified Targets.").font = S

# ============================ 5b. BUYER FIRMS =============================
ws = wb.create_sheet("Buyer Firm Drafts")
header(ws, ["Buyer", "Subject", "Email + follow-up", "Sample rows embedded"])
widths(ws, [26, 40, 90, 46])
ms = conn.execute("SELECT b.name,m.subject,m.body,m.sample_rows FROM messages m "
                  "JOIN buyers b ON b.id=m.buyer_id").fetchall()
for nm, su, bo, sr in ms:
    try: names = ", ".join(x["name"] for x in json.loads(sr)[:4])
    except (json.JSONDecodeError, KeyError, TypeError): names = ""
    ws.append([nm, su, bo, names])
for row in range(2, len(ms) + 2):
    ws.cell(row, 3).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[row].height = 150
zebra(ws, 2, len(ms) + 1, 4)

# ============================ 6. CREDIT LEDGER ============================
ws = wb.create_sheet("Credit Ledger")
header(ws, ["Endpoint", "Calls", "Credits", "Records", "Credits per record"])
widths(ws, [34, 10, 12, 12, 20])
lg = conn.execute("""SELECT endpoint,COUNT(*),SUM(credits),SUM(results)
                     FROM credit_log GROUP BY endpoint
                     ORDER BY SUM(credits) DESC""").fetchall()
r = 2
for ep, ca, cr, rs in lg:
    ws.append([ep, ca, round(cr or 0, 2), rs or 0])
    ws.cell(r, 5, f"=IFERROR(C{r}/D{r},0)").number_format = "0.000"
    r += 1
zebra(ws, 2, r - 1, 5)
ws.cell(r, 1, "TOTAL").font = B
ws.cell(r, 2, f"=SUM(B2:B{r-1})").font = B
ws.cell(r, 3, f"=SUM(C2:C{r-1})").font = B
ws.cell(r, 4, f"=SUM(D2:D{r-1})").font = B
ws["C100"] = f"=C{r}"
ws.cell(r + 2, 1, "Costs are read from the X-Credits-Used response header on every "
                  "call, never estimated. Requests returning zero results cost zero, "
                  "which is how the schema was discovered for free.").font = S

# ============================= 7. METHODOLOGY =============================
ws = wb.create_sheet("Methodology")
widths(ws, [110])
blocks = [
    ("Why wealth management", TITLE),
    ("Crustdata's differentiator is freshness, so the strongest market is the one where "
     "data decays fastest. An advisor who reaches a newly-liquid founder in week two "
     "wins the account. In month nine, someone else is managing the money. A vendor on "
     "a quarterly refresh cycle cannot compete here by definition.", N),
    ("", N),
    ("How the signal is built", TITLE),
    ("Long tenure at a company that raised a late-stage round implies meaningful equity. "
     "A job change straight after implies that equity probably converted to cash. Both "
     "are real, filterable fields on the person index: recently_changed_jobs and "
     "experience.employment_details.current[0].start_date.", N),
    ("", N),
    ("How the schema was discovered", TITLE),
    ("Requests that return no results cost no credits. So the first move was to send "
     "deliberately invalid field names and read the complete valid-field list out of the "
     "400 error bodies. Total cost: zero. This found that company search accepts 10 "
     "filter fields while person search accepts 175, which inverted the pipeline design.", N),
    ("", N),
    ("Cost discipline", TITLE),
    ("Search costs 0.03 credits per result, enrichment costs 1 to 7 per record, a ratio "
     "of roughly 230 to 1. The pipeline therefore searches wide, scores hard, and "
     "enriches only survivors. A disk cache keyed on the request body makes re-runs free, "
     "and a hard reserve floor refuses any call that would breach it.", N),
    ("", N),
    ("What this does not prove", TITLE),
    ("The job-change flag carries no timestamp, so recency is inferred rather than dated. "
     "The buyer list is broad financial services rather than RIAs, because company search "
     "lacks the filter fields to narrow it. Both are stated openly rather than hidden.", N),
    ("", N),
    ("Compliance posture", TITLE),
    ("Professional signals only: public company events and public professional profiles. "
     "No household income, no consumer PII, no inferred net worth. Scoped this way "
     "deliberately so it survives a buyer's legal review.", N),
]
r = 1
for text, font in blocks:
    c = ws.cell(r, 1, text); c.font = font
    c.alignment = Alignment(wrap_text=True, vertical="top")
    if font is N and text: ws.row_dimensions[r].height = 58
    r += 1

# ============================ 8. GTM BRIEF ================================
ws = wb.create_sheet("GTM Brief", 0)
widths(ws, [26, 96])
ws["A1"] = "Crustdata Executive Event Intelligence"; ws["A1"].font = TITLE
ws["A2"] = "Turning real-time executive movements into wealth-management opportunities"
ws["A2"].font = S
brief = [
 ("Market", "Wealth management: RIAs, multi-family offices, private wealth and digital wealth platforms."),
 ("ICP", "Firms whose business model makes newly-transitioning senior executives valuable prospects."),
 ("Signal", "Senior executives who recently changed roles after a long tenure at a substantial employer."),
 ("What it is NOT", "This does not prove anyone realised equity or holds investable assets. It is a timing "
                    "proxy for when someone may reassess their financial strategy."),
 ("Why Crustdata", "Fresh person and company data lets the signal be detected sooner than a periodic dataset. "
                   "Company search exposes 10 filter fields; person search exposes 175, so the signal lives "
                   "on the person index."),
 ("Prototype", f"{funnel.get('raw_people',0):,} people searched -> {funnel.get('excluded',0):,} excluded by "
               f"rule -> {funnel.get('qualified',0):,} qualified opportunities."),
 ("Buyers found", "Named decision makers at right-sized wealth firms, sourced through the person index "
                  "rather than company search. See Outreach List."),
 ("Cost", "See Credit Ledger. Search-first, enrich-second: broad discovery at 0.03 credits per result, "
          "enrichment reserved for the shortlist."),
 ("Next step", "Send the worked example to 10-20 wealth firms and measure reply and meeting rate against "
               "a generic HNW list."),
 ("Hypothesis", "Firms receiving freshly generated executive-transition opportunities will engage at a "
                "higher rate than with static HNW prospect lists."),
 ("Reusability", "The same architecture (detect a transient event, score it, match a buyer, act inside the "
                 "window) transfers to recruiting, lending, insurance, VC and partnerships."),
]
r = 4
for k, v in brief:
    ws.cell(r, 1, k).font = B
    c2 = ws.cell(r, 2, v); c2.font = N
    c2.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[r].height = 42 if len(v) > 110 else 26
    r += 1

# ========================= 9. PROOF OF VALUE ==============================
ws = wb.create_sheet("Proof of Value", 1)
widths(ws, [30, 92])
top_firm = _firms[0] if _firms else ("", "", "a target wealth firm", 0)
ws["A1"] = f"What Crustdata found for {top_firm[2]}"; ws["A1"].font = TITLE
ws["A2"] = "One worked example, end to end"; ws["A2"].font = S
tops = conn.execute("""SELECT p.name,p.title,p.company_name,p.location,s.score
                       FROM people p JOIN scores s ON s.person_id=p.id
                       WHERE s.excluded=0 ORDER BY s.score DESC LIMIT 5""").fetchall()
pv = [("Target profile", "Senior executive, New York or San Francisco, long tenure, "
                         "substantial employer, recent role change."),
      ("Searched", f"{funnel.get('raw_people',0):,} people"),
      ("Excluded by rule", f"{funnel.get('excluded',0):,}"),
      ("Qualified", f"{funnel.get('qualified',0):,}"),
      ("", "")]
for nm, ti, cn, lo, sc in tops:
    pv.append((f"Opportunity ({sc:.2f})", f"{nm}, {ti}, {cn} ({lo})"))
pv += [("", ""),
       ("Why these people", "Recent transition, long prior tenure, large employer, target metro. "
                            "Each factor is a column on Qualified Targets and can be audited."),
       ("What this is", "Not a list of wealthy people. A list of people who recently went through a "
                        "transition that may warrant a planning conversation."),
       ("Recommended action", "Prioritise for a planning-review conversation. No delivery-speed claim is made: the transition flag carries no timestamp."),
       ("The real product", "A watcher on this filter turns a one-time export into continuous prospect "
                            "discovery. That is the difference between selling data and selling a workflow.")]
r = 4
for k, v in pv:
    ws.cell(r, 1, k).font = B if k else N
    c2 = ws.cell(r, 2, v); c2.font = N
    c2.alignment = Alignment(wrap_text=True, vertical="top")
    if len(v) > 100: ws.row_dimensions[r].height = 40
    r += 1
ws.cell(r + 1, 1, "Not yet validated: no wealth firm has confirmed demand. The next step is to "
                  "send this example to 10-20 firms and measure replies.").font = S
ws.cell(r + 1, 1).fill = NOTE

Path("out").mkdir(exist_ok=True)
path = "out/Crustdata_Executive_Event_Intelligence.xlsx"
wb.save(path)
print(f"Wrote {path}")
print(f"  Qualified Targets : {len(q)}")
print(f"  Excluded          : {len(ex)}")
print(f"  Buyers            : {len(bs)}")
print(f"  Buyer firm drafts : {len(ms)}")
print(f"  OUTREACH LIST     : {len(pr)} named contacts with personalised emails")