# Crustdata Executive Event Intelligence

A GTM engineering experiment on the [Crustdata](https://crustdata.com) API.

**The thesis:** I wasn't trying to predict who has money. I was testing whether
Crustdata can identify the moments when a prospect has a new reason to need a
financial product.

Crustdata's differentiator is freshness, so the strongest market is the one where
data decays fastest. A wealth firm that reaches someone in the weeks after a career
transition is having a different conversation than one that reaches them nine months
later. A vendor on a quarterly refresh cycle can't compete on that axis.

---

## Results

| | |
|---|---|
| People searched | 4,039 |
| Excluded by rule | 3,911 |
| Qualified opportunities | 117 |
| High confidence (≥0.75) | 43 |
| Recommended for immediate outreach | 5 |
| Named ICP buyer contacts, with drafted emails | 14 |
| Buyer-side market measured (NY/SF) | 80,467 |
| Credits spent | 224 of 850 |

Deliverable: [`out/Crustdata_Executive_Event_Intelligence.xlsx`](out/)

---

## The signal

A senior executive at a substantial company, with long tenure, flagged as recently
changing roles.

**What it is not:** a liquidity prediction. It does not confirm anyone realised
equity, holds cash, or needs an advisor. Crustdata detects the event; the wealth
manager decides whether it's an opportunity.

**Executive Transition Opportunity Score:** seniority 20%, tenure 20%,
funded-company context 20%, company scale 15%, transition flag 15%, geography 10%.

---

## The engineering decision that shaped everything

Requests that return no results cost no credits. So the first move was to send
deliberately invalid field names and read the complete valid-field list out of the
400 error bodies. Cost: zero.

That surfaced the asymmetry:

| Endpoint | Filterable fields | Funding date? |
|---|---|---|
| `/company/search` | 10 | No |
| `/person/search` | 175 | n/a |

So the pipeline is **person-first**. The company index is a lookup table; the
signal lives on the person index.

The same method found the buyer contacts. Company search returns firms
(MetLife, S&P Global) with no way to narrow by business model. Person search
returns named decision makers at right-sized firms, filterable 175 ways.

---

## Cost model drives the architecture

```
search   0.03 credits / result
enrich   1-7 credits / record     ->  ~230x ratio
```

Search wide, score hard, enrich only survivors. The client:

- reads actual cost from the `X-Credits-Used` response header, never estimates
- caches on a hash of the request body, so re-runs cost nothing
- logs what each cache hit *would* have cost, so unit economics stay honest
- refuses any call that would breach a reserve floor

---

## Pipeline

```
00_reset      clear results (--hard also clears ledger and cache)
02_signal     late-stage companies -> executives -> recent role changers  [paginated]
03_score      exclusions first, then weighted scoring -> funnel.json      [0 credits]
04_enrich     top N only, profile URLs resolved from social_handles
05_buyers     buyer firm universe
09_prospects  named buyer-side decision makers via the person index
10_emails     one email + day-4 follow-up per contact, LLM-generated       [0 credits]
07_economics  cost per qualified opportunity
08_deliverable  the workbook
11_polish     ICP filter and claim-language pass
```

`_probes/` holds the schema-discovery scripts. They cost ~0.1 credits total and
are kept as evidence of how the API surface was mapped.

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # add CRUSTDATA_API_KEY and GROQ_API_KEY
```

Discover the API surface first (near-free):

```bash
python _probes/01_probe.py
python _probes/01b_fields.py
```

Then run:

```bash
python pipeline/00_reset.py --hard
export CO_TARGET=1000 MOVER_TARGET=4000 PROSPECT_TARGET=600 EMAILS=30
python pipeline/02_signal.py
python pipeline/03_score.py
python pipeline/04_enrich.py
python pipeline/05_buyers.py
python pipeline/09_prospects.py
python pipeline/10_emails.py
python pipeline/07_economics.py
python pipeline/08_deliverable.py
```

Every limit is an environment variable, so a smoke run costs about 2 credits:

```bash
export CO_TARGET=10 MOVER_TARGET=10 PROSPECT_TARGET=10 EMAILS=3
```

---

## What I got wrong

The first run returned **619 qualified people**. On inspection it was full of
two-person consultancies and solo founders. Founding a 2-person shop is not a
transition worth an advisor's time. A company-headcount floor cut it to 117 and
moved real operators to the top.

Separately: the tenure field measures time at the **current** employer, and the
change flag doesn't distinguish a departure from an internal promotion. So the
copy says "flagged as recently changing roles", not "left".

---

## Limitations

- The transition flag carries no timestamp, so recency is inferred, not dated
- It doesn't distinguish a departure from an internal move
- Business emails weren't available for this cohort (checked before buying, not after)
- The buyer universe sheet is broad; the actioned list was curated by hand
- **No wealth firm has confirmed demand.** Phase 1 (signal validation) is complete.
  Phase 2 (customer validation) has not started. No traction is claimed.

## Compliance posture

Professional signals only: public company events and public professional profiles.
No household income, no consumer PII, no inferred net worth. Scoped deliberately so
it survives a buyer's legal review.

---

## Reusability

The transferable asset isn't the wealth-management list. It's the method: find where
the API's filter asymmetry is, build on the rich side, score for relevance rather than
volume, and sell the timing rather than the records. The same architecture — detect a
transient event, score it, match a buyer, act inside the window — applies to
recruiting, lending, insurance, VC and partnerships.
