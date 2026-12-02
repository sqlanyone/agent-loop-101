"""EX03 (solution) - Errors are data. A tool that raises must not crash the agent."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from _common import CAMPUS_FUNCTIONS, CAMPUS_TOOLS, blocks, create, json, ok, text_of, warn, warn_judged

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Use the tools for every catalog fact. Be brief."
)
MAX_TURNS = 10


def execute_tool(name, args):
    fn = CAMPUS_FUNCTIONS.get(name)
    if fn is None:
        return f"Unknown tool: {name}", True
    try:
        return json.dumps(fn(**args)), False
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}", True


def run_agent(user_text):
    messages = [{"role": "user", "content": user_text}]
    for _turn in range(1, MAX_TURNS + 1):
        response = create(system=SYSTEM, tools=CAMPUS_TOOLS, messages=messages)
        if response.stop_reason not in ("tool_use", "end_turn"):
            print(f"stopped: {response.stop_reason}")
            return messages
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "end_turn":
            return messages
        results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = execute_tool(block.name, block.input)
                result = {"type": "tool_result", "tool_use_id": block.id, "content": content}
                if is_error:
                    result["is_error"] = True
                results.append(result)
        messages.append({"role": "user", "content": results})
    print("stopped: MAX_TURNS reached")
    return messages


def check():
    assert execute_tool("nope", {}) == ("Unknown tool: nope", True)
    content, err = execute_tool("get_course", {"code": "CSC 999"})
    assert err is True and content.startswith("KeyError")
    content, err = execute_tool("get_course", {})
    assert err is True and content.startswith("TypeError")
    content, err = execute_tool("get_course", {"code": "CSC 211"})
    assert err is False and json.loads(content)["code"] == "CSC 211"

    question = "Use get_course to tell me about CSC 999 and CSC 348."
    messages = run_agent(question)
    results = blocks(messages, "tool_result")
    uses = blocks(messages, "tool_use")
    assert {u.id for u in uses} == {r["tool_use_id"] for r in results}
    for r in results:
        looks_failed = r["content"].split(":")[0].endswith(("Error", "Exception")) or r["content"].startswith(
            "Unknown tool"
        )
        assert bool(r.get("is_error")) == looks_failed
    warn(any(r.get("is_error") for r in results), "the model never hit the CSC 999 error")
    warn_judged(
        question,
        text_of(messages[-1]["content"]),
        "Says CSC 999 is not in the catalog, and describes CSC 348 (Database Systems).",
    )
    ok("ex03  (errors became data; the loop kept going)")


if __name__ == "__main__":
    check()
