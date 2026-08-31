CREATE TABLE IF NOT EXISTS credit_log (
    ts REAL, endpoint TEXT, credits REAL, results INTEGER, note TEXT
);
CREATE TABLE IF NOT EXISTS companies (
    id TEXT PRIMARY KEY, name TEXT, domain TEXT, raw TEXT,
    event_type TEXT, event_date TEXT, fetched_at REAL
);
CREATE TABLE IF NOT EXISTS people (
    id TEXT PRIMARY KEY, name TEXT, title TEXT, company_id TEXT,
    company_name TEXT, location TEXT, profile_url TEXT, raw TEXT,
    fetched_at REAL
);
CREATE TABLE IF NOT EXISTS scores (
    person_id TEXT PRIMARY KEY, score REAL, breakdown TEXT,
    excluded INTEGER DEFAULT 0, exclusion_reason TEXT
);
CREATE TABLE IF NOT EXISTS enriched (
    person_id TEXT PRIMARY KEY, business_email TEXT, raw TEXT
);
CREATE TABLE IF NOT EXISTS buyers (
    id TEXT PRIMARY KEY, name TEXT, domain TEXT, hq TEXT,
    headcount INTEGER, tier TEXT, raw TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    buyer_id TEXT PRIMARY KEY, subject TEXT, body TEXT, sample_rows TEXT
);
CREATE TABLE IF NOT EXISTS cache_log (
    ts REAL, endpoint TEXT, est_credits REAL, note TEXT
);
CREATE TABLE IF NOT EXISTS prospects (
    id TEXT PRIMARY KEY, name TEXT, title TEXT, seniority TEXT,
    firm TEXT, firm_headcount INTEGER, firm_industry TEXT,
    city TEXT, profile_url TEXT, score REAL, raw TEXT
);
CREATE TABLE IF NOT EXISTS prospect_emails (
    prospect_id TEXT PRIMARY KEY, subject TEXT, body TEXT,
    followup_subject TEXT, followup_body TEXT, sample_used TEXT
);