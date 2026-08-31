
import os

def _n(name, default):
    """Limits overridable by env so a smoke run costs almost nothing."""
    try: return int(os.environ.get(name, default))
    except ValueError: return default

# ---- verified operators ----
# =, !=, <, =<, >, =>, in, not_in, contains, not_contains,
# is_null, is_not_null, (.), (!), [.], has_all, geo_distance, geo_exclude

def cond(field, op, value):
    return {"field": field, "type": op, "value": value}

def AND(*conditions):
    """Verified: op/conditions envelope is the one the API accepts."""
    return {"op": "and", "conditions": list(conditions)}

# ================= COMPANY SEARCH (only 10 fields accepted) =================
CO_ROUND_TYPE   = "funding.last_round_type"        # OK, 3,965,992 docs
CO_INDUSTRIES   = "basic_info.industries"          # OK, 41,569,379 docs
CO_HEADCOUNT    = "basic_info.employee_count_range"# OK
CO_HQ           = "locations.headquarters"         # OK
CO_NAME         = "basic_info.name"                # OK
CO_DOMAIN       = "basic_info.primary_domain"      # OK

# verified values from autocomplete
LATE_ROUNDS = ["series_c", "series_d", "series_e", "series_f", "series_g"]
COMPANY_SEARCH_LIMIT = _n("CO_LIMIT", 120)

# ================= PERSON SEARCH (175 fields accepted) ======================
P_TITLE      = "basic_profile.normalized_title.matched_title"
P_DEPT       = "basic_profile.normalized_title.department"
P_CITY       = "basic_profile.location.city"
P_COMPANY    = "experience.employment_details.current.company_name"
P_START      = "experience.employment_details.current.start_date"
P_HEADCOUNT  = "experience.employment_details.current.company_headcount_latest"
P_SENIORITY  = "experience.employment_details.current.seniority_level"
P_JOBCHANGE  = "recently_changed_jobs"
P_UPDATED    = "basic_profile.last_updated"
P_YOE        = "years_of_experience"

# verified values from autocomplete
EXEC_TITLES = ["Founder", "Founder & CEO", "CEO & Founder", "Founder, CEO",
               "Founder and President", "Founder & Chief Executive Officer",
               "Founder & Director", "Founder and Managing Partner"]
EXEC_DEPT = ["Executive Leadership"]
TARGET_CITIES = ["New York", "San Francisco"]
PERSON_SEARCH_LIMIT = _n("P_LIMIT", 100)

# ============================ BUYERS (List A) ===============================
BUYER_INDUSTRIES = ["Investment Management", "Financial Services"]
BUYER_SEARCH_LIMIT = _n("B_LIMIT", 60)

# ============================== SCORING =====================================
# No funding-DATE filter exists, so recency is derived from tenure and
# job-change flags rather than event date. Weights reflect that.
# EXECUTIVE TRANSITION OPPORTUNITY SCORE
# This does NOT claim a liquidity event occurred. It ranks how likely an
# executive transition is to warrant a financial-planning conversation.
WEIGHTS = {
    "seniority":      0.20,  # decision rights and typical equity participation
    "tenure":         0.20,  # years accrued at one employer
    "funded_company": 0.20,  # employer appears in our late-stage funded set
    "company_scale":  0.15,  # headcount; a 2-person shop is not an opportunity
    "transition":     0.15,  # recently_changed_jobs flag
    "geo_match":      0.10,
}
SCORE_NAME = "Executive Transition Opportunity Score"

# A founder of a sub-scale company had no equity event worth an advisor's time.
MIN_COMPANY_HEADCOUNT = _n("MIN_HC", 25)
HEADCOUNT_SCORE = [(1000, 1.00), (500, 0.92), (200, 0.82),
                   (100, 0.70), (50, 0.55), (25, 0.40)]

ROUND_SCORE = {"series_g":1.0,"series_f":1.0,"series_e":0.9,"series_d":0.8,
               "series_c":0.7,"series_b":0.45,"series_a":0.2,
               "seed":0.05,"series_unknown":0.3}

SENIORITY_SCORE = {"founder":1.0,"co-founder":1.0,"ceo":1.0,"chief":0.9,
                   "president":0.85,"c_suite":0.95,"vp":0.6,"director":0.4}

MIN_TENURE_MONTHS = 24          # exclusion: too new to hold real equity
ENRICH_TOP_N = _n("ENRICH_N", 25)
MOVER_SEARCH_LIMIT = _n("MOVER_LIMIT", 60)
COMPANY_NAME_CAP = _n("CO_NAMES", 60)

# paginated targets (total records to retrieve, not per-request limit)
CO_TARGET     = _n("CO_TARGET", 1000)
EXEC_TARGET   = _n("EXEC_TARGET", 1500)
MOVER_TARGET  = _n("MOVER_TARGET", 3000)
BUYER_TARGET  = _n("BUYER_TARGET", 1000)
PAGE_SIZE     = _n("PAGE_SIZE", 100)

# ---------------- BUYER-SIDE CONTACTS (who actually receives the email) ------
P_CUR_INDUSTRY = "experience.employment_details.current.company_industries"
P_CUR_HC       = "experience.employment_details.current.company_headcount_latest"
P_CUR_SENIOR   = "experience.employment_details.current.seniority_level"

WEALTH_INDUSTRIES = ["Investment Management", "Financial Services",
                     "Investment Banking", "Venture Capital and Private Equity"]
BUYER_SENIORITY   = ["CXO", "Founder", "Owner", "Partner", "Director", "VP"]
BUYER_DEPTS       = ["Executive Leadership", "Sales", "Business Development",
                     "Finance", "Operations"]
# A real RIA, not MetLife and not a two-person shop.
BUYER_HC_MIN   = _n("BUYER_HC_MIN", 20)
BUYER_HC_MAX   = _n("BUYER_HC_MAX", 3000)
PROSPECT_TARGET = _n("PROSPECT_TARGET", 600)
EMAILS_TO_WRITE = _n("EMAILS", 30)
SCORE_THRESHOLD = 0.55

# ============================== ECONOMICS ===================================
CREDITS_PER_DOLLAR = 10.0
AVG_HNW_ACCOUNT = 2_000_000
ADVISOR_FEE_PCT = 0.01