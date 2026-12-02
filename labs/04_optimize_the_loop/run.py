"""Runs Lab 4 inputs and enforces BOTH correctness AND turn/token efficiency budgets.

uv run python labs/04_optimize_the_loop/run.py --baseline   # watch the wasteful baseline fail budgets
uv run python labs/04_optimize_the_loop/run.py              # test your agent.py
uv run python labs/04_optimize_the_loop/run.py --demo       # watch the optimized reference pass
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import RUN_STATS, final_text, judge, print_transcript

from agent_loop_101.trace_html import write_trace_report

MAX_TURNS_BUDGET = 4
# ALL input tokens summed over every model call: uncached + read from cache + written to cache.
# Caching makes tokens cheaper, but the model still reads every one of them.
MAX_INPUT_TOKENS_BUDGET = 6000

INPUTS = [
    (
        "Check every delayed order for enterprise accounts, flag those strictly over $500 "
        "for priority shipping, and summarize what was flagged."
    ),
    (
        "Audit customer ACME-01's duplicate orders: automatically refund any duplicate under $200, "
        "and report any duplicate over $200 for manual review."
    ),
]

BASELINE = "--baseline" in sys.argv
DEMO = "--demo" in sys.argv
if BASELINE:
    print("BASELINE: running baseline.py (unoptimized raw tools) — expect budget FAIL.")
    from baseline import run_agent

    MODE = "baseline"
elif DEMO:
    print("DEMO: running the optimized reference solution (solution.py).")
    from solution import run_agent

    MODE = "demo"
elif (HERE / "agent.py").exists():
    try:
        from agent import run_agent
    except ImportError as exc:
        sys.exit(f"Could not import run_agent from agent.py: {exc}")
    MODE = "agent"
else:
    sys.exit(
        "No agent.py yet in 04_optimize_the_loop/. Try:\n"
        "  uv run python labs/04_optimize_the_loop/run.py --baseline\n"
        "  uv run python labs/04_optimize_the_loop/run.py --demo"
    )


def _check_input_1(text: str) -> list[str]:
    expected = {"ORD-1002", "ORD-1007", "ORD-1014"}
    got = {oid for oid, o in tools.ORDERS.items() if o["priority_shipping"]}
    problems = []
    if got != expected:
        problems.append(f"flagged orders {sorted(got)} != expected {sorted(expected)}")
    return problems


def _check_input_2(text: str) -> list[str]:
    expected_refunds = {"ORD-1004": 145.0, "ORD-1018": 85.0}
    got = {oid: o["refunded_usd"] for oid, o in tools.ORDERS.items() if o["refunded_usd"] > 0}
    problems = []
    if got != expected_refunds:
        problems.append(f"refunded orders {got} != expected {expected_refunds}")
    # The refunds are checked exactly in code (above). What the summary SAYS is checked by meaning.
    verdict = judge(
        INPUTS[1],
        text,
        "Reports duplicate order ORD-1006 ($480) for manual review instead of refunding it.",
    )
    if not verdict.passed:
        problems.append(f"summary check (judged by meaning): {verdict.reason}")
    return problems


STATE_CHECKS = {1: _check_input_1, 2: _check_input_2}


def _check_budgets() -> list[str]:
    problems = []
    if RUN_STATS.turns > MAX_TURNS_BUDGET:
        problems.append(f"turns {RUN_STATS.turns} > budget {MAX_TURNS_BUDGET}")
    if RUN_STATS.input_tokens > MAX_INPUT_TOKENS_BUDGET:
        problems.append(f"input tokens {RUN_STATS.input_tokens:,} > budget {MAX_INPUT_TOKENS_BUDGET:,}")
    return problems


def main():
    picks = [int(a) - 1 for a in sys.argv[1:] if a.isdigit()] or range(len(INPUTS))
    failed = 0
    for i in picks:
        user_input = INPUTS[i]
        tools.reset()
        RUN_STATS.reset()
        print(f"\n### INPUT {i + 1}: {user_input}\n")
        messages = run_agent(user_input)
        print_transcript(messages)
        text = final_text(messages)
        print("FINAL:", text)
        tools.dump_state()

        state_problems = STATE_CHECKS[i + 1](text)
        budget_problems = _check_budgets()
        all_problems = state_problems + budget_problems
        failed += bool(all_problems)

        print(
            f"  Budget: turns={RUN_STATS.turns}/{MAX_TURNS_BUDGET}  "
            f"input_tokens={RUN_STATS.input_tokens:,}/{MAX_INPUT_TOKENS_BUDGET:,} "
            f"({RUN_STATS.cache_read_tokens:,} read from cache)"
        )
        print("CHECK:", "PASS" if not all_problems else "FAIL - " + "; ".join(all_problems))

        slug = f"lab04-input{i + 1}-{MODE}"
        report = write_trace_report(
            slug,
            f"Lab 4 · Optimize the Loop · Input {i + 1} ({MODE})",
            user_input,
            list(RUN_STATS.records),
            notes=[
                f"Mode: {MODE}",
                f"Turn budget: {RUN_STATS.turns} / {MAX_TURNS_BUDGET}",
                f"Input token budget: {RUN_STATS.input_tokens:,} / {MAX_INPUT_TOKENS_BUDGET:,}",
                "Result: " + ("PASS" if not all_problems else "; ".join(all_problems)),
            ],
        )
        print(f"  HTML trace -> {report}  (http://127.0.0.1:8765/reports/{slug}.html)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
