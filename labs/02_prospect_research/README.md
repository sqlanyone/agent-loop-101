# Lab 2: Sales-prospect research agent with an approval gate

## The world you are working in, in plain words

> A **CRM** ("customer relationship management") stores sales contacts: name, title, email, company, and
> how many days since someone last reached out. **Enrichment** asks an external API for company facts
> (size, funding, tech stack, news). You are building a research + outreach assistant — and **no email
> may go out without a human approving it in code**.

## Your task

Build `agent.py` exposing `run_agent(user_input: str) -> list`:
- `tools.search_contacts(query=None, industry=None, stage=None, min_days_since_contact=None)`
- `tools.enrich_company(domain)` — raises `tools.RateLimited` on the first call for `acme.example` (transient: a retry succeeds) and `tools.EnrichmentError` for unknown domains (`globex.example`).
- `tools.send_email(to, subject, body)` — does NOT ask for approval; your loop must enforce the gate and honor `AUTO_APPROVE=yes|no` in `os.environ` (set automatically by `--approve=yes|no`). Omitting `--approve` / `AUTO_APPROVE` lets you test interactive `[y/N]` prompts (`run.py` prints `CHECK: SKIPPED` in interactive mode).

## Run it

```bash
uv run python labs/02_prospect_research/run.py --approve=yes
uv run python labs/02_prospect_research/run.py --approve=no
uv run python labs/02_prospect_research/run.py --approve=yes --demo
```

## Stretch: research as a sub-agent

Wrap `search_contacts` + `enrich_company` inside a `research_prospect` sub-agent running on `SCOUT_MODEL`
(from `common.py`), leaving `send_email` and the approval gate in the main agent. Compare total input
tokens before and after in the generated HTML trace reports (via `make explain` or the printed links).
