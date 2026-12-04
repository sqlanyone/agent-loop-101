# Glossary: plain-English guide

Keep this open as you work through the lessons and labs. Every term is explained in plain words
and connected to what you run in this repo (see [`PATTERNS_AND_SOURCES.md`](PATTERNS_AND_SOURCES.md)
for production trade-offs and primary sources).

## Day-one words

- **`uv run`**: `uv` installs this project's Python packages and runs scripts cleanly. `uv run python file.py` means "run `file.py` with the exact right environment."
- **token**: the unit a model reads and bills by — roughly three-quarters of a word. Prices are quoted per **million** tokens (so `$2 / $10` means $2 per 1,000,000 input tokens and $10 per 1,000,000 output tokens — a single lesson call costs a fraction of a cent).
- **system prompt**: standing instructions for the whole conversation, sent separately from `messages`.
- **`stop_reason`**: the API's one-word answer to "why did the model stop?" (`end_turn`, `tool_use`, `max_tokens`, `refusal`).
- **HTTP 400**: the API's "bad request" error — you sent a malformed message sequence, and the error text explains which rule broke.

## Core concepts

**agent**: a program that asks a model what to do next, executes the requested tools, feeds results back, and repeats until the model says the task is done.

**agent loop**: the `for` loop in your code (`lessons/04_the_loop.py`). Call the model → if `stop_reason == "tool_use"`, run every requested tool and append all results in one `user` message → call again → stop on `end_turn`, `max_tokens`, `refusal`, or `MAX_TURNS`.

**tool**: a Python function you expose to the model via a name, plain-English description, and **JSON schema** (`input_schema`). For your own tools, the model never executes code — it asks you to run it by returning a `tool_use` block.

**deterministic tool**: plain code with exact rules (same input → same output, instant, free, testable). Example: `calculate_gpa` in `src/agent_loop_101/catalog.py`.

**agent as a tool (sub-agent)**: a tool whose implementation runs another agent loop with its own system prompt, tools, and messages list. Example: `course_scout` in `lessons/05_two_kinds_of_tools.py` reads ~11,000 tokens of syllabi on a smaller model and hands back a ~150-token summary.

**`is_error`**: an optional boolean flag (`"is_error": True`) on a `tool_result` block telling the model that a tool call failed so it can read the error text and recover instead of crashing your loop (`exercises/ex03_errors.py`, Lab 1).

**workflow vs. agent**: if the steps are known in advance, write a fixed workflow (your code calls functions and the model in a fixed order). Reach for an agent loop only when the model must decide the next step.

**context / context window**: everything sent to the model on one call (system prompt, tool schemas, messages, tool results). The context window is the maximum size (in tokens) the model can read at once.

**stateless**: the Messages API keeps nothing between calls. You hold the conversation list in memory (or a file/database) and resend it every turn.

**prompt caching**: when the beginning of your request matches a recent call word for word (same system prompt, tools, and earlier messages), providers discount that repeated prefix. It saves money and latency; it is not memory.

**input tokens (three fields)**: `response.usage` splits the input into `input_tokens` (not cached), `cache_read_input_tokens`, and `cache_creation_input_tokens`. The model reads all three, so the real context size is their sum (`token_usage(response.usage).context` in this repo). Once the cache hits, `input_tokens` alone can drop to a handful of tokens while the model still reads thousands.

**compaction**: shrinking a long conversation by summarizing older turns into a short note and starting a fresh conversation from it (`lessons/06_context_and_turns.py`). Summaries are lossy — durable facts belong in structured notes, not prose summaries.

**approval gate**: an `if` check in your loop that pauses for human confirmation before running a dangerous write tool (like `send_email` in Lab 2). Prompts steer; code guarantees.

**prompt injection**: text hidden inside *data* (a support ticket, syllabus, or web page) that tries to issue commands to the model (e.g., ticket `T-105` in Lab 1). Treat tool outputs strictly as data, and back prompt rules with code guards.

**structured output**: a reply that follows a JSON schema you sent with the request, so code can read it without guessing (`lessons/08_structured_output.py`). The schema guarantees the shape (keys, types, allowed words). It does not guarantee that the values are true, so your code still checks them.

**JSON schema**: a description of the shape of some JSON: which keys exist, the type of each value, and which values are allowed (`enum`). A tool's `input_schema` and a structured reply both use one.

**nullable field**: a field that may be `null`. A required field with no `null` option forces the model to write a value even when the input does not contain one. Allow `null` wherever "the text does not say" is a real answer.

**decision model**: a model that returns a typed answer (a yes/no probability, one choice from a list, or a score) and no text. Some providers offer one as a cheaper option for sorting and checking jobs. It is the same idea as structured output with a very small schema.

**eval (evaluation)**: running a repeatable set of test cases multiple times and measuring pass rate, tool trajectories, turn count, and **cost per completed task** (`lessons/07_eval_it.py`) before and after a change.

**LLM judge**: a second (usually smaller/cheaper) model call that grades whether an agent's free-text answer meets an expectation by meaning rather than brittle exact-string matching (`src/agent_loop_101/judge.py`, `lessons/07_eval_it.py`).

**harness**: everything around the model that runs and constrains it — the loop, tool wrappers, context management, guardrails, and verification checks. Even this repo's `AGENTS.md` + Socratic tutor skill is a harness!
