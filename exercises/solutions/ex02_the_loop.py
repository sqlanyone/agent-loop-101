"""EX02 (solution) - Write the agent loop from scratch."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from _common import CALL_COUNT, CAMPUS_FUNCTIONS, CAMPUS_TOOLS, blocks, create, json, ok, text_of, warn_judged

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Use the tools for every catalog fact. Be brief."
)
MAX_TURNS = 10


def run_tool(name, args):
    return json.dumps(CAMPUS_FUNCTIONS[name](**args))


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
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": run_tool(block.name, block.input),
                    }
                )
        messages.append({"role": "user", "content": results})
    print("stopped: MAX_TURNS reached")
    return messages


def check():
    calls_before = CALL_COUNT["n"]
    question = (
        "I finished CSC 111. List the CSC courses I'm eligible for right now, "
        "and for each one tell me how many open seats its best section has."
    )
    messages = run_agent(question)
    calls = CALL_COUNT["n"] - calls_before
    roles = [m["role"] for m in messages]
    assert len(messages) > 1
    assert roles[0] == "user"
    assert all(a != b for a, b in zip(roles, roles[1:], strict=False))
    assert roles[-1] == "assistant"
    uses, results = blocks(messages, "tool_use"), blocks(messages, "tool_result")
    assert uses
    assert {u.id for u in uses} == {r["tool_use_id"] for r in results}
    assert calls >= 2
    final = text_of(messages[-1]["content"])
    warn_judged(
        question,
        final,
        "Names CSC 211 and CSC 212 as the CSC courses the student can take now, each with an open-seat count.",
    )
    ok(f"ex02  ({calls} model calls, {len(uses)} tool calls)")


if __name__ == "__main__":
    check()
