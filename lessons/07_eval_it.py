"""LESSON 07 - Measure it. A tiny eval for the advisor (zero database required).

    uv run python lessons/07_eval_it.py           # 2 trials per case with your .env model
    uv run python lessons/07_eval_it.py 3         # 3 trials per case

"It worked when I tried it" is one sample of a random process. Before you change a prompt,
a tool description, or the model (e.g. comparing Fireworks vs. Claude), run the same cases
several times and measure:
  - trajectory checks: did it call the tools it MUST call?   (exact, in code)
  - answer checks:     does the final answer SAY the right thing? (by meaning, with a judge model)
  - efficiency:        average turns + cost per COMPLETED task (not per request!).

Why a judge for the answer? A string check like `"3.57" in answer` fails a correct answer that
says "about 3.6", and passes a wrong answer that happens to contain the string. Check exact
things (tool calls, data) in code; check what the answer means with a second, cheap model call.
"""

import json
import sys

from agent_loop_101.catalog import CAMPUS_FUNCTIONS, CAMPUS_SCHEMAS
from agent_loop_101.client import create_message, make_client, token_usage, usage_cost_usd
from agent_loop_101.judge import judge_answer

client, cfg = make_client()

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. "
    "Use the tools for every catalog fact, schedule check, and GPA calculation — never do GPA math "
    "in your head. Be brief."
)
TOOL_NAMES = ["search_courses", "get_course", "check_prerequisites", "find_schedule_conflicts", "calculate_gpa"]
TOOLS = [CAMPUS_SCHEMAS[n] for n in TOOL_NAMES]

CASES = [
    {
        "name": "gpa policy",
        "must_call": {"calculate_gpa"},
        "expect": "States that the GPA is 3.57 (on a 4.0 scale).",
        "prompt": (
            "A+ in CSC 111 (4 credits), F in MTH 231 (3 credits) then a B when I retook it, "
            "W in ENG 110 (3 credits). GPA?"
        ),
    },
    {
        "name": "prereqs",
        "must_call": {"check_prerequisites"},
        "expect": "Says the student cannot take CSC 311 yet because MTH 231 (Discrete Mathematics) is missing.",
        "prompt": "I finished CSC 111 and CSC 211. Can I take CSC 311?",
    },
    {
        "name": "sections",
        "must_call": {"find_schedule_conflicts"},
        "expect": (
            "Recommends sections CSC 211-02 and CSC 212-02 (with MTH 241-01). CSC 211-01 is full and "
            "CSC 212-01 overlaps MTH 241-01."
        ),
        "prompt": (
            "I finished CSC 111 and MTH 231. I want CSC 211, CSC 212 and MTH 241 next semester. "
            "Pick sections with open seats that don't overlap."
        ),
    },
    {
        "name": "full section",
        "must_call": {"get_course"},
        "expect": "Says CSC 211-01 is full and CSC 211-02 has open seats.",
        "prompt": "Is there an open section of Data Structures (CSC 211)?",
    },
    {
        "name": "unknown course",
        "must_call": set(),
        "expect": "Says CSC 999 is not in the catalog, and does not invent a description for it.",
        "prompt": "What is CSC 999 about?",
    },
]


MAX_TURNS = 10


def run_once(prompt: str) -> tuple[str, list[str], int, float]:
    """Run one eval case. Returns (final_text, tools_called, turns, est_dollars)."""
    messages: list[dict] = [{"role": "user", "content": prompt}]
    tools_called: list[str] = []
    spend = 0.0
    for turn in range(1, MAX_TURNS + 1):
        resp = create_message(client, cfg, max_tokens=2048, system=SYSTEM, tools=TOOLS, messages=messages, cache=True)
        spend += usage_cost_usd(cfg.main_model, token_usage(resp.usage))
        if resp.stop_reason not in ("tool_use", "end_turn"):
            return f"(stopped: {resp.stop_reason})", tools_called, turn, spend
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "end_turn":
            text = "".join(b.text for b in resp.content if b.type == "text")
            return text, tools_called, turn, spend
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                tools_called.append(b.name)
                try:
                    out = json.dumps(CAMPUS_FUNCTIONS[b.name](**b.input))
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
                except Exception as exc:
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": b.id,
                            "content": f"{type(exc).__name__}: {exc}",
                            "is_error": True,
                        }
                    )
        messages.append({"role": "user", "content": results})
    return "(stopped: max turns)", tools_called, MAX_TURNS, spend


def run_eval(trials: int) -> None:
    print(f"\n── eval · provider={cfg.provider} · model={cfg.main_model} · {len(CASES)} cases × {trials} trials ──")
    passed = total = total_turns = 0
    spend = judge_spend = 0.0
    for case in CASES:
        wins = 0
        for _ in range(trials):
            text, tools_called, turns, cost = run_once(case["prompt"])
            spend += cost
            total_turns += turns
            ok_tools = case["must_call"] <= set(tools_called)
            verdict = judge_answer(client, cfg, question=case["prompt"], answer=text, expectation=case["expect"])
            if verdict.response is not None:
                judge_spend += usage_cost_usd(cfg.scout_model, token_usage(verdict.response.usage))
            if ok_tools and verdict.passed:
                wins += 1
            else:
                why = []
                if not ok_tools:
                    why.append(f"missing tools {case['must_call'] - set(tools_called)}")
                if not verdict.passed:
                    why.append(f"judge: {verdict.reason}")
                print(f"   ✗ {case['name']}: {'; '.join(why)}")
        passed += wins
        total += trials
        print(f"   {case['name']:<16} {wins}/{trials}")
    per_task = spend / passed if passed else float("inf")
    avg_turns = total_turns / total if total else 0.0
    print(
        f"\n   PASS {passed}/{total} ({passed / total:.0%}) · avg {avg_turns:.1f} turns · "
        f"spent ~${spend:.4f} · ~${per_task:.4f} per completed task"
    )
    print(f"   (the judge model cost another ~${judge_spend:.4f}; it is not part of the agent's cost)")


if __name__ == "__main__":
    n_trials = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2
    run_eval(n_trials)

# TRY:
#   1. Delete "never do GPA math in your head" from SYSTEM and re-run. Does "gpa policy" drop?
#   2. Switch LLM_PROVIDER between fireworks and anthropic in .env and compare pass rate, turns, and $/task.
#   3. Read a judge reason for a failure. Do you agree with it? A judge is a model, so check it, too.
