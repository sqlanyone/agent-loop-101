# Labs: build and optimize agent loops yourself

Four hands-on builds (about 45–60 minutes each; Lab 4 can take longer) with deterministic end-state checks (`CHECK: PASS`).
Each lab gives you a simulated world (Python dicts in memory, so nothing real is emailed,
refunded, or deleted) and connects to the real API configured in `.env` (Fireworks AI or Anthropic).

| Lab | You build | Core concept |
|---|---|---|
| `01_ticket_triage/` | Support-ticket triage agent | Core loop, `is_error`, prompt injection in data (T-105), optional JSON-file memory |
| `02_prospect_research/` | Sales-prospect research + outreach agent | Code-enforced approval gate, transient (`RateLimited`) vs. permanent errors |
| `03_file_organizer/` | File-organizer over a simulated filesystem | Batched tool calls, stuck-loop detector, normalizing model slips in code |
| `04_optimize_the_loop/` | Order-ops agent under strict turn & token budgets | **Context & turn optimization**: coarse-grained tools, payload pruning, batching |

## How each lab is laid out

```
tools.py      simulated world + Python functions (given)
run.py        runs fixed inputs, prints transcripts + checks (given)
README.md     brief, tool contract, run commands
solution.py   annotated reference solution (`run.py --demo`)
agent.py      YOU write this
```

> **Always run labs through `run.py`** (never `python agent.py` directly): `run.py` adds `labs/` to
> `sys.path` so `from common import call_model` and `import tools` resolve cleanly.

Each `agent.py` exposes one function:

```python
def run_agent(user_input: str) -> list:   # returns the full messages list
```

Start with:

```python
from common import call_model
import tools
```

## How to run

```bash
uv run python labs/01_ticket_triage/run.py           # run your agent.py on all inputs
uv run python labs/01_ticket_triage/run.py 2         # run only input #2
uv run python labs/01_ticket_triage/run.py --demo    # watch the reference solution
```

For Lab 2 (approval gate), test both human-decision paths non-interactively (works on macOS, Linux,
and Windows):

```bash
uv run python labs/02_prospect_research/run.py --approve=yes
uv run python labs/02_prospect_research/run.py --approve=no
```

(`AUTO_APPROVE=yes|no` in the environment is also supported.)

For Lab 4 (optimization), compare the wasteful baseline against your `agent.py`:

```bash
uv run python labs/04_optimize_the_loop/run.py --baseline
uv run python labs/04_optimize_the_loop/run.py
```

Every `run.py` run also saves an interactive HTML trace report in `_local/reports/` and prints a
`file://` link that opens it straight from disk. `make explain` lists every report on one page.
