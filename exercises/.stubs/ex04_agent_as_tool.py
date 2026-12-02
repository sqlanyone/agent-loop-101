"""EX04 - Wrap an agent as a tool.  (≈15 min)

The advisor below already has the campus tools. Give it a TUTOR: a second agent
with its own system prompt that explains CS concepts for beginners.

1. TUTOR_SYSTEM: the tutor's system prompt.
2. explain_concept(topic) -> str: run the tutor as a sub-agent with
   loop(TUTOR_SYSTEM, user_text=..., tools=[], functions={}, depth=1) and return its text.
3. EXPLAIN_TOOL: the schema the ADVISOR sees. From the advisor's point of view it's
   just another tool: name "explain_concept", one required string "topic".

Then answer in a comment at the bottom: when would you NOT use an agent-as-tool?

Run:  uv run python exercises/ex04_agent_as_tool.py
"""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from _common import CAMPUS_FUNCTIONS, CAMPUS_TOOLS, create, json, ok, text_of, warn, warn_judged

TRACE = []
MAX_TURNS = 10


def loop(system, user_text, tools, functions, depth=0):
    """The agent loop (ex02). Returns the final text."""
    messages = [{"role": "user", "content": user_text}]
    for _ in range(MAX_TURNS):
        response = (
            create(system=system, tools=tools, messages=messages) if tools else create(system=system, messages=messages)
        )
        if response.stop_reason not in ("tool_use", "end_turn"):
            return f"(stopped: {response.stop_reason})"
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "end_turn":
            return text_of(response.content)
        results = []
        for b in response.content:
            if b.type == "tool_use":
                TRACE.append((depth, b.name))
                print("  " * depth + f"  → {b.name}({json.dumps(b.input)[:80]})")
                try:
                    content, err = json.dumps(functions[b.name](**b.input), default=str), False
                except Exception as exc:
                    content, err = f"{type(exc).__name__}: {exc}", True
                res = {"type": "tool_result", "tool_use_id": b.id, "content": content}
                if err:
                    res["is_error"] = True
                results.append(res)
        messages.append({"role": "user", "content": results})
    return "(stopped: too many turns)"


# ---- your code below -------------------------------------------------------

TUTOR_SYSTEM = "..."


# Run the tutor with loop(TUTOR_SYSTEM, ..., tools=[], functions={}, depth=1) and return its text.
def explain_concept(topic): ...


EXPLAIN_TOOL = {
    # what the ADVISOR sees
}

# ---- self-check ------------------------------------------------------------

ADVISOR_SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Catalog facts come "
    "from tools. For concept explanations, use explain_concept and pass its explanation on. Be brief."
)


def check():
    assert EXPLAIN_TOOL.get("name") == "explain_concept", "EXPLAIN_TOOL needs name 'explain_concept'"
    assert EXPLAIN_TOOL.get("input_schema", {}).get("required") == ["topic"], "input_schema.required must be ['topic']"
    tutor_texts = []

    def explain_and_keep(topic):
        tutor_texts.append(explain_concept(topic))
        return tutor_texts[-1]

    question = "Big-O notation scares me. Explain it simply, then tell me which course in the catalog teaches it."
    answer = loop(
        ADVISOR_SYSTEM,
        question,
        tools=[*CAMPUS_TOOLS, EXPLAIN_TOOL],
        functions={**CAMPUS_FUNCTIONS, "explain_concept": explain_and_keep},
    )
    print("\n" + answer + "\n")
    warn((0, "explain_concept") in TRACE, "the advisor never called explain_concept; testing your tutor directly")
    if not tutor_texts:
        tutor_texts.append(explain_concept("Big-O notation"))
    assert all(isinstance(t, str) and t.strip() for t in tutor_texts), (
        f"explain_concept must return the tutor's text as a non-empty string, got {tutor_texts!r:.200}"
    )
    warn(any(name in ("search_courses", "get_course") for _, name in TRACE), "the advisor didn't look the course up")
    warn_judged(
        question,
        answer,
        "Explains Big-O notation in simple words and names a catalog course that teaches it, "
        "such as CSC 211 (Data Structures) or CSC 311 (Algorithms).",
    )
    ok("ex04  (advisor → tutor sub-agent → advisor)")


if __name__ == "__main__":
    check()

# When would you NOT use an agent-as-tool?
#   (your answer)
