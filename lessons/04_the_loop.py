"""LESSON 04 - The agent loop. Lesson 03's two calls, generalized into a `for` loop.

    uv run python lessons/04_the_loop.py

The AGENT LOOP is the repeat in your code:
call the model; if it asks for tools, run them, send the results back, call again.
Stop when it answers instead.

    call model ─▶ stop_reason == "tool_use"? ─yes─▶ run EVERY tool_use block ─▶ send ALL results ─┐
        ▲                     │ no                                                                 │
        │                     ▼                                                                    │
        │          end_turn: done.   max_tokens or refusal: stop and say why.                      │
        └──────────────────────────────────────────────────────────────────────────────────────────┘

The four protocol rules:
  1. Append the assistant message, with its tool_use blocks, BEFORE the tool results.
  2. Every tool_use id gets exactly one tool_result, in the very next user message.
  3. All results go in ONE user message (splitting them discourages parallel tool calls).
  4. stop_reason tells you why you stopped. Only end_turn means done. max_tokens (cut off) or
     refusal (declined): stop, say why, and do NOT save a cut-off reply (a half-written tool_use
     can never be answered and breaks every later call in that conversation).
  Plus a safety limit, MAX_TURNS: a confused model must not loop forever.
"""

import json

from agent_loop_101.catalog import CAMPUS_SCHEMAS, check_prerequisites, get_course, search_courses
from agent_loop_101.client import create_message, make_client, token_usage

client, cfg = make_client()
MAX_TURNS = 10  # safety limit: a confused model must not loop forever

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Use the tools for every catalog fact. Be brief."
)

TOOL_FUNCTIONS = {
    "search_courses": search_courses,
    "get_course": get_course,
    "check_prerequisites": check_prerequisites,
}
TOOLS = [CAMPUS_SCHEMAS[name] for name in TOOL_FUNCTIONS]


def execute_tool(name: str, args: dict) -> tuple[str, bool]:
    """Run one tool. Never raise: errors go back to the model as text it can read."""
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return f"Unknown tool: {name}", True
    try:
        return json.dumps(fn(**args)), False
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}", True


def run_agent(user_text: str) -> list[dict]:
    messages: list[dict] = [{"role": "user", "content": user_text}]
    for turn in range(1, MAX_TURNS + 1):
        response = create_message(
            client, cfg, max_tokens=4096, system=SYSTEM, tools=TOOLS, messages=messages, cache=True
        )
        used = token_usage(response.usage)  # all input = uncached + cache read + cache write
        print(
            f"\n[turn {turn}] stop_reason={response.stop_reason}  "
            f"({used.context:,} in, {used.cache_read:,} of them from cache / {used.output:,} out)"
        )
        if response.stop_reason not in ("tool_use", "end_turn"):
            # Cut off (max_tokens) or declined (refusal). Do not save a half-written reply.
            print(f"stopped: {response.stop_reason}")
            return messages
        messages.append({"role": "assistant", "content": response.content})  # 1. keep turn as-is
        if response.stop_reason == "end_turn":  # 2. done
            return messages
        results = []  # 3. run EVERY tool_use
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = execute_tool(block.name, block.input)
                flag = "ERROR " if is_error else ""
                print(f"  {block.name}({json.dumps(block.input)}) -> {flag}{content[:150]}")
                result = {"type": "tool_result", "tool_use_id": block.id, "content": content}
                if is_error:
                    result["is_error"] = True
                results.append(result)
        messages.append({"role": "user", "content": results})  # 4. ALL results, ONE msg
    print("stopped: MAX_TURNS reached")
    return messages


messages = run_agent(
    "I finished CSC 111 and MTH 231. Am I allowed to take Algorithms? "
    "If not, what should I take first? Also, does CSC 999 exist?"
)
last = messages[-1]["content"]
final = "".join(getattr(b, "text", "") for b in last) if isinstance(last, list) else str(last)
print("\nFINAL:", final)
print("messages in the conversation:", len(messages))
