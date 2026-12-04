# agent-loop-101

Build an AI agent from scratch over the raw Messages API: **one HTTP endpoint, a `for` loop, clean
tools, and measurable evals.** No frameworks, no Docker, no database required.

Works out of the box with **either** **Fireworks AI** (open-weight models via Fireworks'
Anthropic-compatible Messages API) **or** **Anthropic** (Claude) — using the exact same loop.

---

## Start here (recommended): learn side-by-side with a coding agent

This repo is built for an **agentic, two-pane learning workflow (Chat + Browser)** — no manual
command wrangling or boilerplate typing required. **You are the architect; the coding agent is your
hands:** it runs setup, lessons, labs, and edits files strictly to implement the design decisions
you specify in chat, while keeping a Socratic guardrail (`AGENTS.md` +
`.agents/skills/socratic-tutor/SKILL.md`) so it **never auto-solves or spoils solutions**. (If you
prefer editing Python files by hand, that works seamlessly too.)

1. **Clone the repo and open the folder in your coding agent** (Antigravity, Claude Code, Codex,
   Cursor, etc.) — no `.env` file or terminal commands needed yet.
2. **Say:**
   > *"Start me on agent-loop-101"*
3. **Learn side-by-side:** your agent starts with the offline interactive explainer (no API key
   required) and runs a quick 3-question diagnostic. When you reach Lesson 01, enter your API key
   directly in your local `.env` file and keep it out of chat. From there, your agent pastes key
   code snippets and raw output right in chat, implements your exercise/lab designs faithfully so
   you can debug real transcripts and HTML trace charts (served locally at the address the agent
   gives you, or opened as direct offline `.html` files if localhost is restricted), and tracks your progress in `_local/progress.md`.

### The 2-hour core path (with or without an agent)

1. **Explainer 1 (2 min, no API key needed):** Open [**The Raw Agent Loop**](https://sqlanyone.github.io/agent-loop-101/explainers/01-the-agent-loop.html)
   (live in your browser, or offline via `make explain`) to step through a real two-tool turn before
   reading any code.
2. **Lessons 01–04 (15 min):** One raw call, stateless resending, one manual tool trip, and the
   canonical 20-line loop.
3. **Drill `ex02_the_loop.py` (20 min):** Write the agent loop from a blank stub until it passes
   cleanly (reset with `./exercises/reset.sh ex02` and try to beat 10 minutes).
4. **Explainer 2 + Lesson 05 (15 min):** Open [**Optimizing Context and Turns**](https://sqlanyone.github.io/agent-loop-101/explainers/02-context-and-turns.html),
   then run Lesson 05 with `--ablate` to compare sub-agent isolation side-by-side in `_local/reports/`.
5. **Build a lab (45–60 min):** Start with **Lab 1** (ticket triage + prompt injection). For **Lab 4**
   (turn & context optimization), work through Lessons 06–07 and `ex03` first.

**Next, when code reads the answer (30 min):** Open [**Structured Output**](https://sqlanyone.github.io/agent-loop-101/explainers/03-structured-output.html),
run Lesson 08, then drill `ex05_structured_output.py`.

---

## Setup & providers

Requires **[uv](https://docs.astral.sh/uv/getting-started/installation/)**, basic Python (functions,
dicts, `try/except`, JSON), and **one** API key (Fireworks AI *or* Anthropic).

<details>
<summary><strong>Manual CLI setup (if you are not using a coding agent, or on Windows)</strong></summary>

```bash
# macOS / Linux (using make)
make setup                 # installs Python 3.14 (or uses Python >= 3.12) and syncs packages
cp .env.example .env       # open .env locally and set FIREWORKS_API_KEY or ANTHROPIC_API_KEY
make doctor                # verifies config + runs two tiny live calls (main + scout model)
make explain               # serves explainers & trace reports; prints its address (default http://127.0.0.1:8765)
```

Without `make` (e.g., Windows PowerShell):

```powershell
uv sync --locked
Copy-Item .env.example .env # open .env locally and set FIREWORKS_API_KEY or ANTHROPIC_API_KEY
uv run python -m agent_loop_101.doctor
uv run python -m agent_loop_101.explain_server
```

</details>

### Dual-provider support & what API pricing actually costs

Because Fireworks AI exposes an Anthropic-compatible Messages API (`https://api.fireworks.ai/inference`),
switching between open-weight models and Claude requires **zero changes to your agent loop**
([`client.py`](src/agent_loop_101/client.py) isolates the handful of provider-specific options):

| Provider | `.env` key | Default Main Model *(In / Out per 1M)* | Default Scout Model *(In / Out per 1M)* |
|---|---|---|---|
| **Fireworks AI** (open-weight) | `FIREWORKS_API_KEY` | `accounts/fireworks/models/kimi-k3p1-pro` *($2.00 / $10.00)* | `accounts/fireworks/models/deepseek-v4p1-flash` *($0.30 / $1.20)* |
| **Anthropic** (Claude) | `ANTHROPIC_API_KEY` | `claude-sonnet-5-5` *($2.00 / $10.00)* | `claude-haiku-5-5` *($0.10 / $0.50)* |

> **New to API pricing and caching?**
> - **API keys are pay-as-you-go** (separate from a Claude.ai or ChatGPT chat subscription).
> - **`$2 / $10` is per 1,000,000 tokens — not per request.** A typical single-call lesson uses
>   ~500–2,000 tokens (under a penny). As a rough estimate, working through the whole repo is
>   typically under **$1–$2 total** depending on models and retries (check your provider dashboard for
>   exact spend).
> - **Prompt caching discounts repeated prefixes by ~90–95%** (e.g. `$0.10/M` cached input on Sonnet
>   5.5, `$0.20/M` on Kimi K3.1 Pro, `$0.006/M` on DeepSeek V4.1 Flash) — cheaper on your bill, though
>   cached tokens still fill the model's context window.
> - Reference prices as of Dec 2026; check your provider dashboard for current billing. Override
>   models anytime with `MAIN_MODEL=...` and `SCOUT_MODEL=...` in `.env` (and set
>   `LLM_PROVIDER=fireworks|anthropic` if both keys are present).

---

## The canonical loop

```python
def run_agent(messages):
    for turn in range(1, MAX_TURNS + 1):
        response = create_message(client, cfg, system=SYSTEM, tools=TOOLS, messages=messages, cache=True)
        if response.stop_reason not in ("tool_use", "end_turn"):
            return messages  # cut off / refused: don't save
        messages.append({"role": "assistant", "content": response.content})  # 1. keep turn as-is
        if response.stop_reason == "end_turn":  # 2. done
            return messages
        results = []  # 3. run EVERY tool_use
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = execute_tool(block.name, block.input)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": content,
                        **({"is_error": True} if is_error else {}),
                    }
                )
        messages.append({"role": "user", "content": results})  # 4. ALL results, ONE msg
    return messages
```

The four protocol rules:
1. Append the `assistant` message (with its `tool_use` blocks) **before** tool results — otherwise HTTP 400.
2. Every `tool_use.id` needs exactly one `tool_result` in the very next `user` message — otherwise HTTP 400.
3. Put **all** `tool_result` blocks in **one** `user` message (splitting them discourages parallel tool calling).
4. Check `stop_reason` **before** saving: only `end_turn` means done; a `max_tokens` cut-off can leave a half-written `tool_use` that breaks every later call.

---

## Curriculum map

### Lessons (`lessons/`) — run top to bottom

| File | Concept | Run |
|---|---|---|
| `01_one_call.py` | Raw request/response, `content` blocks, `stop_reason`, tokens | `uv run python lessons/01_one_call.py` |
| `02_stateless.py` | The API keeps no state; watch input tokens grow each turn | `uv run python lessons/02_stateless.py` |
| `03_one_tool.py` | One tool round trip by hand (no loop yet) | `uv run python lessons/03_one_tool.py` |
| `04_the_loop.py` | Generalize into the canonical `for` loop + 4 rules + `MAX_TURNS` | `uv run python lessons/04_the_loop.py` |
| `05_two_kinds_of_tools.py` | Deterministic tools vs. sub-agent (`course_scout`) + `--ablate` comparison | `uv run python lessons/05_two_kinds_of_tools.py 3` |
| `06_context_and_turns.py` | Token growth, lossy summarization vs. structured durable notes | `uv run python lessons/06_context_and_turns.py` |
| `07_eval_it.py` | Trajectory checks in code, answer checks by meaning (a judge model), turns, and cost per completed task | `uv run python lessons/07_eval_it.py` |
| `08_structured_output.py` | A JSON schema for the reply: prose vs. a row code can store, nullable fields, the same schema as a tool | `uv run python lessons/08_structured_output.py` |

### Exercises (`exercises/`) — 10–15 min self-checked drills
- `ex01_tool_schema.py` — Write a Python tool + JSON schema
- `ex02_the_loop.py` — Write the agent loop from scratch (timed drill)
- `ex03_errors.py` — Catch exceptions and return `is_error: True` as data
- `ex04_agent_as_tool.py` — Wrap a sub-agent behind a standard tool schema
- `ex05_structured_output.py` — Turn an email into a row with a schema, then check the values in code

### Labs (`labs/`) — end-to-end builds with `CHECK: PASS`
- `01_ticket_triage/` — Triage support tickets, handle `KeyError`, resist prompt injection (`T-105`)
- `02_prospect_research/` — Code-enforced human approval gate (`--approve=yes|no`), transient 429 retry
- `03_file_organizer/` — Batched tool calls, stuck-loop detector, normalizing model slips in code
- `04_optimize_the_loop/` — **Beat strict turn & token budgets** (`<= 4 turns`, `<= 6,000 input tokens`) via coarse-grained tools, payload pruning, and batching

### Docs & Visualizers (`docs/`)
- [**Interactive Explainers Home**](https://sqlanyone.github.io/agent-loop-101/) — Live browser landing page (`docs/index.html`; also works 100% offline via `make explain`)
- [**Explainer 1: The Raw Agent Loop**](https://sqlanyone.github.io/agent-loop-101/explainers/01-the-agent-loop.html) — Interactive loop step player (`docs/explainers/01-the-agent-loop.html`)
- [**Explainer 2: Optimizing Context and Turns**](https://sqlanyone.github.io/agent-loop-101/explainers/02-context-and-turns.html) — Context & turn optimization comparator (`docs/explainers/02-context-and-turns.html`)
- [**Explainer 3: Structured Output**](https://sqlanyone.github.io/agent-loop-101/explainers/03-structured-output.html) — From a prose reply to a row that code can store (`docs/explainers/03-structured-output.html`)
- [`docs/GLOSSARY.md`](docs/GLOSSARY.md) — Plain-English glossary
- [`docs/PATTERNS_AND_SOURCES.md`](docs/PATTERNS_AND_SOURCES.md) — Production patterns, trade-offs & verified primary sources

Every run of Lessons 05–06 and Labs 1–4 writes a self-contained HTML trace report to `_local/reports/`.
Run `make explain` (or let your coding agent launch it) and open the address it prints (by default
`http://127.0.0.1:8765`; it moves to the next free port if another program uses that one) to browse
explainers and your own traces side-by-side. Each run also prints a `file://` link that opens its
report straight from disk.

---

## Quality checks

```bash
make check          # ruff format check + ruff lint + pyright strict typecheck (src/) + offline pytest
make test-live      # optional live API smoke tests (uses your .env key; a few cents)
make check-release  # maintainers: make check + confirm every exercise still equals its blank stub
```

## Acknowledgments

Standing on the shoulders of great open-source work:
- The built-in Socratic tutor harness (`.agents/skills/socratic-tutor/SKILL.md`) is adapted from
  Jane Street's [`socratic-tutor`](https://github.com/janestreet/agent_skills/blob/master/socratic-tutor/SKILL.md) skill.
- The self-contained offline HTML explainers and side-by-side trace artifacts (`.agents/skills/explainer/SKILL.md`)
  are inspired by [`ThariqS/html-effectiveness`](https://github.com/ThariqS/html-effectiveness).

## License

MIT — see [`LICENSE`](LICENSE).
