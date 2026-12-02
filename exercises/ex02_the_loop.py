"""EX02 - Write the agent loop from scratch.  (≈15 min, target: under 10 min the second time)

Write run_agent(user_text) -> messages. Use create(...) from _common (it calls the Messages API
using whichever provider is configured in .env), the given SYSTEM, CAMPUS_TOOLS, and
run_tool(name, args) -> str.

Loop rules:
  - call the model with the whole messages list
  - stop_reason tells you why you stopped. Only end_turn means done. max_tokens (cut off) or
    refusal (declined): stop and say why, and do not save that reply.
  - otherwise append the assistant turn: {"role": "assistant", "content": response.content}
  - end_turn  -> return messages
  - tool_use  -> run EVERY tool_use block, and append ONE user message holding
    a tool_result for each: {"type": "tool_result", "tool_use_id": ..., "content": ...}
  - never make more than MAX_TURNS calls

Run:  uv run python exercises/ex02_the_loop.py
"""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from _common import CALL_COUNT, CAMPUS_FUNCTIONS, CAMPUS_TOOLS, blocks, create, json, ok, text_of, warn_judged

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Use the tools for every catalog fact. Be brief."
)
MAX_TURNS = 10


def run_tool(name, args):
    return json.dumps(CAMPUS_FUNCTIONS[name](**args))


# ---- your code below -------------------------------------------------------


def run_agent(user_text):
    messages = [{"role": "user", "content": user_text}]
    # for turn in range(1, MAX_TURNS + 1):
    #     response = create(system=SYSTEM, tools=CAMPUS_TOOLS, messages=messages)
    #     ...
    return messages


# ---- self-check ------------------------------------------------------------


def check():
    calls_before = CALL_COUNT["n"]
    question = (
        "I finished CSC 111. List the CSC courses I'm eligible for right now, "
        "and for each one tell me how many open seats its best section has."
    )
    messages = run_agent(question)
    calls = CALL_COUNT["n"] - calls_before
    roles = [m["role"] for m in messages]
    assert len(messages) > 1, "run_agent returned only the user message: the model was never called"
    assert roles[0] == "user", f"the first message must be the user's: {roles}"
    assert all(a != b for a, b in zip(roles, roles[1:], strict=False)), f"roles must alternate: {roles}"
    assert roles[-1] == "assistant", f"the conversation should end with the model's answer (assistant): {roles}"
    uses, results = blocks(messages, "tool_use"), blocks(messages, "tool_result")
    assert uses, "the model never used a tool - did you pass tools=CAMPUS_TOOLS?"
    assert {u.id for u in uses} == {r["tool_use_id"] for r in results}, (
        "every tool_use id needs exactly one tool_result"
    )
    assert calls >= 2, (
        f"create() counted {calls} model call(s); a tool round trip needs at least 2. Call the model "
        "through create() from _common, and call it again after you send the tool results."
    )
    final = text_of(messages[-1]["content"])
    warn_judged(
        question,
        final,
        "Names CSC 211 and CSC 212 as the CSC courses the student can take now, each with an open-seat count.",
    )
    ok(f"ex02  ({calls} model calls, {len(uses)} tool calls)")


if __name__ == "__main__":
    check()
