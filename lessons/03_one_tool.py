"""LESSON 03 - One tool, by hand. A tool is a function you wrote that the model can ask your code to run.

    uv run python lessons/03_one_tool.py

You tell the model the tool's name, what it does, and what inputs it needs (a JSON schema).
The model asks for it by name; your code runs it. No loop yet: just the two calls a tool needs.

For YOUR tools, the model never runs code. It ASKS you to run a tool by replying with
stop_reason="tool_use" and a tool_use block. You run it, send the result back, and call again.
"""

import json

from agent_loop_101.client import create_message, make_client

client, cfg = make_client()


# ---------------------------------------------------------------- the tool: plain Python
def calculate_gpa(grades: list[dict]) -> dict:
    points = {
        "A+": 4.0,
        "A": 4.0,
        "A-": 3.7,
        "B+": 3.3,
        "B": 3.0,
        "B-": 2.7,
        "C+": 2.3,
        "C": 2.0,
        "C-": 1.7,
        "D": 1.0,
        "F": 0.0,
    }
    total_credits = sum(g["credits"] for g in grades)
    return {"gpa": round(sum(points[g["grade"]] * g["credits"] for g in grades) / total_credits, 2)}


# ---------------------------------------------------------------- what the model sees: a JSON schema
TOOLS = [
    {
        "name": "calculate_gpa",
        "description": (
            "Compute a credit-weighted GPA on the 4.0 scale. Always use this instead of doing math yourself."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "grades": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"credits": {"type": "number"}, "grade": {"type": "string"}},
                        "required": ["credits", "grade"],
                    },
                }
            },
            "required": ["grades"],
        },
    }
]

messages: list[dict] = [
    {"role": "user", "content": "GPA for: A in a 4-credit class, B+ in a 3-credit class, C in a 3-credit class?"},
]

# ---------------------------------------------------------------- call 1: the model asks for the tool
r1 = create_message(client, cfg, max_tokens=2048, tools=TOOLS, messages=messages)
print("call 1 stop_reason:", r1.stop_reason)  # -> tool_use
tool_use = next(b for b in r1.content if b.type == "tool_use")
print("tool_use block:    ", tool_use.name, json.dumps(tool_use.input))
print("tool_use id:       ", tool_use.id)  # remember this id

# ---------------------------------------------------------------- WE run the tool (the model never does)
result = calculate_gpa(**tool_use.input)
print("we ran it ->       ", result)

# ---------------------------------------------------------------- call 2: send the result back
messages.append({"role": "assistant", "content": r1.content})  # 1. the model's turn, as-is
messages.append(
    {
        "role": "user",
        "content": [
            {  # 2. the result, as a USER message
                "type": "tool_result",
                "tool_use_id": tool_use.id,  #    ...matched by id
                "content": json.dumps(result),  #    ...as a string
            }
        ],
    }
)
r2 = create_message(client, cfg, max_tokens=2048, tools=TOOLS, messages=messages)
print("\ncall 2 stop_reason:", r2.stop_reason)  # -> end_turn
print("answer:", "".join(b.text for b in r2.content if b.type == "text"))

print("\nroles:", [m["role"] for m in [*messages, {"role": "assistant"}]])
# Notice: tool_result travels in a message with role "user", even though no human wrote it.
# In the Messages API, "user" means "not the model". Your code is a user, too.
#
# TRY: skip step 1 (comment out appending r1.content) and run again. Read the 400 error. The wording
#   depends on your provider, but the meaning is the same. Anthropic says:
#   Every tool_result block must match a tool_use block in the immediately preceding assistant message.
