# Lab 4: Optimize the loop (turns & context window)

## Why this lab exists

Getting an agent to work is step one. Step two is **cutting turn count and context tokens without
losing accuracy** — so your loop stays fast, affordable, and reliable under load.

A naive agent that wraps raw backend APIs directly works, but burns 5–10 turns and ~38,000–62,000
input tokens per request because every bloated JSON blob gets resent on every subsequent turn.

## The brief

You have a simulated Order Ops backend (`tools.py`) with 18 orders and 6 customers:
- `tools.list_order_ids()` — returns all 18 order IDs (no filters)
- `tools.get_order_raw(order_id)` — returns a huge raw record (~2.3 KB each, full of warehouse scan logs, webhook payloads, and audit hashes)
- `tools.get_customer_raw(customer_id)` — returns a huge raw customer record (~1.6 KB each, full of marketing telemetry)
- `tools.flag_priority(order_id)` — marks an order for priority shipping
- `tools.issue_refund(order_id, amount_usd)` — refunds an order

Watch the naive baseline fail the efficiency budget first:

```bash
uv run python labs/04_optimize_the_loop/run.py --baseline
```

Then write **`agent.py`** exposing `run_agent(user_input: str) -> list` so **both inputs** pass:
1. All **correctness checks** (exact orders flagged / refunded, no unauthorized refund over $200)
2. **Turn budget:** `<= 4` model calls per input
3. **Context budget:** `<= 6,000` input tokens summed across all calls per input. This counts
   **all** input: uncached tokens, tokens read from the prompt cache, and tokens written to it.
   (`usage.input_tokens` alone is only the uncached part. With caching on, it can drop to single
   digits while the model still reads thousands of tokens.)

## The four optimization levers

1. **Coarse-grained, filtered tools:** Don't make the model call `list_order_ids()` and then fetch 18 records. Build a Python wrapper tool like `find_orders(tier=..., status=..., min_amount=..., customer_id=..., duplicates_only=...)` that filters in deterministic code!
2. **Prune payloads before they enter context:** Strip warehouse barcode logs, webhook blobs, and marketing telemetry in Python; return only the fields the model needs to decide.
3. **Batch writes (or parallel `tool_use`):** Let the model flag multiple orders in one tool call or one turn instead of one round trip per order.
4. **Enforce policy in code:** For Input 2 ("refund duplicates under $200 automatically; report any over $200 for manual review"), enforce the `$200` auto-refund ceiling in `execute_tool` as well as in the prompt.

## Run it

```bash
uv run python labs/04_optimize_the_loop/run.py --baseline     # wasteful baseline (passes state, fails budget)
uv run python labs/04_optimize_the_loop/run.py 1 --baseline   # just input #1
uv run python labs/04_optimize_the_loop/run.py                # your agent.py
uv run python labs/04_optimize_the_loop/run.py --demo         # optimized reference solution
```

Compare the generated HTML trace reports using `make explain` (or open the printed `file://` links).
