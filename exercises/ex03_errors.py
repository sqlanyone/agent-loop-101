"""EX03 - Errors are data. A tool that raises must not crash the agent.  (≈10 min)

1. Write execute_tool(name, args) -> (content_string, is_error). It NEVER raises:
     unknown tool name  -> ("Unknown tool: <name>", True)
     success            -> (json.dumps(result), False)
     any exception      -> ("<ExceptionClassName>: <message>", True)
2. In run_agent, add "is_error": True to a tool_result ONLY when the tool failed.

Then the model reads the error and explains it, instead of your program crashing.

Run:  uv run python exercises/ex03_errors.py
"""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from _common import CAMPUS_FUNCTIONS, CAMPUS_TOOLS, blocks, create, json, ok, text_of, warn, warn_judged

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Use the tools for every catalog fact. Be brief."
)
MAX_TURNS = 10

# ---- your code below -------------------------------------------------------


def execute_tool(name, args): ...  # -> (content_string, is_error). Never raise.


def run_agent(user_text):
    messages = [{"role": "user", "content": user_text}]
    # same loop as ex02, but use execute_tool and add "is_error": True only on failures
    return messages


# ---- self-check ------------------------------------------------------------


def check():
    got = execute_tool("nope", {})
    assert got == ("Unknown tool: nope", True), f"expected ('Unknown tool: nope', True), got {got!r}"
    content, err = execute_tool("get_course", {"code": "CSC 999"})
    assert err is True and content.startswith("KeyError"), (content, err)
    content, err = execute_tool("get_course", {})
    assert err is True and content.startswith("TypeError"), "missing argument -> TypeError, as data"
    content, err = execute_tool("get_course", {"code": "CSC 211"})
    assert err is False and json.loads(content)["code"] == "CSC 211"

    question = "Use get_course to tell me about CSC 999 and CSC 348."
    messages = run_agent(question)
    results = blocks(messages, "tool_result")
    uses = blocks(messages, "tool_use")
    assert {u.id for u in uses} == {r["tool_use_id"] for r in results}, "every tool_use needs a tool_result"
    for r in results:
        looks_failed = r["content"].split(":")[0].endswith(("Error", "Exception")) or r["content"].startswith(
            "Unknown tool"
        )
        assert bool(r.get("is_error")) == looks_failed, f"is_error doesn't match the result: {r}"
    warn(any(r.get("is_error") for r in results), "the model never hit the CSC 999 error")
    warn_judged(
        question,
        text_of(messages[-1]["content"]),
        "Says CSC 999 is not in the catalog, and describes CSC 348 (Database Systems).",
    )
    ok("ex03  (errors became data; the loop kept going)")


if __name__ == "__main__":
    check()
