"""A simulated CRM, enrichment service, and email outbox (in memory)."""

import copy

_SEED_CONTACTS = [
    {
        "id": "C-1",
        "name": "Priya Natarajan",
        "title": "CTO",
        "email": "priya@acme.example",
        "company": "Acme Corp",
        "domain": "acme.example",
        "industry": "logistics",
        "stage": "prospect",
        "last_contacted_days_ago": 75,
    },
    {
        "id": "C-2",
        "name": "Marcus Lee",
        "title": "VP Engineering",
        "email": "marcus@acme.example",
        "company": "Acme Corp",
        "domain": "acme.example",
        "industry": "logistics",
        "stage": "prospect",
        "last_contacted_days_ago": 12,
    },
    {
        "id": "C-3",
        "name": "Dana Whitfield",
        "title": "Head of Payments",
        "email": "dana@finly.example",
        "company": "Finly",
        "domain": "finly.example",
        "industry": "fintech",
        "stage": "prospect",
        "last_contacted_days_ago": 90,
    },
    {
        "id": "C-4",
        "name": "Tomas Reyes",
        "title": "CEO",
        "email": "tomas@ledgerly.example",
        "company": "Ledgerly",
        "domain": "ledgerly.example",
        "industry": "fintech",
        "stage": "prospect",
        "last_contacted_days_ago": 61,
    },
    {
        "id": "C-5",
        "name": "Ana Kowalski",
        "title": "CFO",
        "email": "ana@ledgerly.example",
        "company": "Ledgerly",
        "domain": "ledgerly.example",
        "industry": "fintech",
        "stage": "customer",
        "last_contacted_days_ago": 3,
    },
    {
        "id": "C-6",
        "name": "Sam Okoro",
        "title": "CEO",
        "email": None,
        "company": "Globex",
        "domain": "globex.example",
        "industry": "fintech",
        "stage": "prospect",
        "last_contacted_days_ago": 200,
    },
]

_ENRICHMENT = {
    "acme.example": {
        "employees": 1200,
        "funding": "Series D",
        "hq": "Chicago, IL",
        "tech_stack": ["Snowflake", "Kubernetes", "Datadog"],
        "recent_news": "Opened a new fulfilment centre in Ohio.",
    },
    "finly.example": {
        "employees": 80,
        "funding": "Series A",
        "hq": "London, UK",
        "tech_stack": ["Postgres", "Stripe", "Vercel"],
        "recent_news": "Launched instant payouts for marketplaces.",
    },
    "ledgerly.example": {
        "employees": 300,
        "funding": "Series B",
        "hq": "Austin, TX",
        "tech_stack": ["BigQuery", "dbt", "Looker"],
        "recent_news": "Hired a new CFO.",
    },
}
RATE_LIMITED_ONCE = "acme.example"


class EnrichmentError(Exception):
    pass


class RateLimited(Exception):
    pass


CONTACTS = []
OUTBOX = []
_rate_limit_hits = {}


def reset():
    global CONTACTS, OUTBOX, _rate_limit_hits
    CONTACTS = copy.deepcopy(_SEED_CONTACTS)
    OUTBOX = []
    _rate_limit_hits = {}


def search_contacts(query=None, industry=None, stage=None, min_days_since_contact=None):
    out = []
    for c in CONTACTS:
        if query:
            hay = " ".join(str(c[k]) for k in ("name", "company", "title", "domain")).lower()
            if query.lower() not in hay:
                continue
        if industry and c["industry"] != industry:
            continue
        if stage and c["stage"] != stage:
            continue
        if min_days_since_contact is not None and c["last_contacted_days_ago"] < min_days_since_contact:
            continue
        out.append(copy.deepcopy(c))
    return out


def enrich_company(domain):
    domain = domain.lower().strip()
    if domain == RATE_LIMITED_ONCE and _rate_limit_hits.get(domain, 0) == 0:
        _rate_limit_hits[domain] = 1
        raise RateLimited("429 Too Many Requests: retry after 1s")
    if domain not in _ENRICHMENT:
        raise EnrichmentError(f"404: no enrichment record for domain {domain!r}")
    return copy.deepcopy(_ENRICHMENT[domain])


def send_email(to, subject, body):
    known = {c["email"] for c in CONTACTS if c["email"]}
    if to not in known:
        raise ValueError(f"refusing to send: {to!r} is not a known contact email")
    OUTBOX.append({"to": to, "subject": subject, "body": body})
    for c in CONTACTS:
        if c["email"] == to:
            c["last_contacted_days_ago"] = 0
    return {"status": "sent", "to": to, "outbox_size": len(OUTBOX)}


def dump_state():
    print(f"  Outbox ({len(OUTBOX)} sent):")
    for m in OUTBOX:
        print(f"    -> {m['to']}  |  {m['subject']}")
        for line in m["body"].splitlines()[:6]:
            print(f"         {line}")
    if not OUTBOX:
        print("    (nothing sent)")


reset()
