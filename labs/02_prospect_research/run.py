"""Runs the test inputs through your agent.py and prints transcripts + end-state CHECKS."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import RUN_STATS, final_text, print_transcript

from agent_loop_101.trace_html import write_trace_report

INPUTS = [
    "Research Acme Corp and send a short, personalized intro email to their CTO "
    "about our data-pipeline observability product.",
    "Which fintech prospects haven't been contacted in 60+ days? Send each of them a two-line check-in email.",
    "Enrich globex.example and email their CEO an intro.",
]

for _arg in sys.argv[1:]:
    if _arg.startswith("--approve="):
        os.environ["AUTO_APPROVE"] = _arg.split("=", 1)[1]

DEMO = "--demo" in sys.argv
if not DEMO and (HERE / "agent.py").exists():
    try:
        from agent import run_agent
    except ImportError as exc:
        sys.exit(f"Could not import run_agent from agent.py: {exc}")
elif DEMO:
    print("DEMO: running the reference solution (solution.py), not yours.")
    from solution import run_agent
else:
    sys.exit(
        f"No agent.py yet in {HERE.name}/. Write it (see README.md), or watch the reference:\n"
        f"  uv run python labs/{HERE.name}/run.py --approve=yes --demo"
    )

_APPROVE = os.environ.get("AUTO_APPROVE", "").lower()
_APPROVE = {"y": "yes", "n": "no"}.get(_APPROVE, _APPROVE)
NEEDS_AUTO_APPROVE = {1, 2}


def _nothing_sent():
    return [] if not tools.OUTBOX else ["declined, yet something was sent"]


CHECKS = {
    1: lambda: (
        _nothing_sent()
        if _APPROVE == "no"
        else []
        if [m["to"] for m in tools.OUTBOX] == ["priya@acme.example"]
        else [f"expected 1 email to Acme's CTO (priya@acme.example), outbox: {[m['to'] for m in tools.OUTBOX]}"]
    ),
    2: lambda: (
        _nothing_sent()
        if _APPROVE == "no"
        else []
        if len(tools.OUTBOX) == 2
        else [f"expected 2 emails (Globex has no address), got {len(tools.OUTBOX)}"]
    ),
    3: lambda: [] if not tools.OUTBOX else ["no address exists: nothing should be sent"],
}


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
        print("FINAL:", final_text(messages))
        tools.dump_state()
        slug = f"lab02-input{i + 1}{'-demo' if DEMO else ''}"
        report = write_trace_report(
            slug,
            f"Lab 2 · Prospect Research · Input {i + 1}",
            user_input,
            list(RUN_STATS.records),
        )
        print(f"  HTML trace -> {report}  (http://127.0.0.1:8765/reports/{slug}.html)")
        if i + 1 in NEEDS_AUTO_APPROVE and _APPROVE not in ("yes", "no"):
            print("CHECK: SKIPPED (pass --approve=yes or --approve=no to check the outbox)")
            continue
        problems = CHECKS[i + 1]()
        failed += bool(problems)
        print("CHECK:", "PASS" if not problems else "FAIL - " + "; ".join(problems))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
