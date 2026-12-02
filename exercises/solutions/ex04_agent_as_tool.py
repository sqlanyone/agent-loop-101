"""EX04 (solution) - Wrap an agent as a tool."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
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


TUTOR_SYSTEM = (
    "You are a patient CS tutor for first-year students. Explain the concept in plain words, with one "
    "tiny Python example. Under 150 words."
)


def explain_concept(topic):
    print(f"    [sub-agent tutor starts: {topic!r}]")
    return loop(TUTOR_SYSTEM, f"Explain: {topic}", tools=[], functions={}, depth=1)


EXPLAIN_TOOL = {
    "name": "explain_concept",
    "description": (
        "Ask the CS tutor (a separate agent) to explain a computer-science concept for a beginner. "
        "Use when the student is confused about a topic, not for catalog questions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"topic": {"type": "string"}},
        "required": ["topic"],
    },
}

ADVISOR_SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. Catalog facts come "
    "from tools. For concept explanations, use explain_concept and pass its explanation on. Be brief."
)


def check():
    assert EXPLAIN_TOOL["name"] == "explain_concept"
    assert EXPLAIN_TOOL["input_schema"]["required"] == ["topic"]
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
    warn((0, "explain_concept") in TRACE, "the advisor never called explain_concept; testing directly")
    if not tutor_texts:
        tutor_texts.append(explain_concept("Big-O notation"))
    assert all(isinstance(t, str) and t.strip() for t in tutor_texts)
    warn(any(name in ("search_courses", "get_course") for _, name in TRACE), "did not look course up")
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
#   When the job is a fixed computation or lookup (GPA, schedule conflicts): a deterministic function
#   is exact, instant, and free. Use a sub-agent when the subtask needs judgment or open-ended steps,
#   or to keep a large subtask's context out of the parent's conversation.
