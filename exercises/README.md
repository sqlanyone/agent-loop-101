# Exercises: short practice drills

Five short live drills (~10–15 minutes each) with built-in self-checks. Every exercise calls the real
API configured in `.env` (Fireworks AI or Anthropic).

Checks on **your code** (`assert`) fail loudly if something is wrong. Checks on **what the model
chose to do** (`warn`) only print a note — a non-deterministic model won't break your test.

| Exercise | What you build | Run |
|---|---|---|
| `ex01_tool_schema.py` | Write a tool function + its JSON schema | `uv run python exercises/ex01_tool_schema.py` |
| `ex02_the_loop.py` | Write the agent loop from scratch (target: <10 min on repeat) | `uv run python exercises/ex02_the_loop.py` |
| `ex03_errors.py` | Catch exceptions and return `is_error: True` tool results | `uv run python exercises/ex03_errors.py` |
| `ex04_agent_as_tool.py` | Wrap a sub-agent behind a normal tool schema | `uv run python exercises/ex04_agent_as_tool.py` |
| `ex05_structured_output.py` | Write a schema for the reply, then check the values in code | `uv run python exercises/ex05_structured_output.py` |

Reset any exercise back to its blank stub to practice again:

```bash
./exercises/reset.sh ex02    # reset one exercise
./exercises/reset.sh all     # reset all five
```

Reference answers live in `exercises/solutions/` — try on your own (or with the repo's Socratic
tutor!) before peeking.
