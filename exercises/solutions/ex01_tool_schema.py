"""EX01 (solution) - Write a tool: the Python function AND the schema the model reads."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from _common import catalog, create, ok, warn


def find_open_sections(course_code):
    course = catalog.get_course(course_code)
    return [
        {"id": s["id"], "days": s["days"], "start": s["start"], "end": s["end"], "seats": s["seats"]}
        for s in course["sections"]
        if s["seats"] > 0
    ]


TOOL = {
    "name": "find_open_sections",
    "description": (
        "List the sections of one course that still have open seats. Use it when the student "
        "asks what they can still register for, or which sections aren't full."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"course_code": {"type": "string", "description": "Course code like 'CSC 211'."}},
        "required": ["course_code"],
    },
}


def check():
    got = find_open_sections("CSC 211")
    assert [s["id"] for s in got] == ["CSC 211-02"], f"expected only CSC 211-02, got {got}"
    assert set(got[0]) == {"id", "days", "start", "end", "seats"}
    try:
        find_open_sections("CSC 999")
        raise AssertionError("unknown course should raise KeyError")
    except KeyError:
        pass

    assert TOOL.get("name") == "find_open_sections"
    assert len(TOOL.get("description", "")) >= 40
    schema = TOOL.get("input_schema", {})
    assert schema.get("type") == "object"
    assert schema.get("properties", {}).get("course_code", {}).get("type") == "string"
    assert schema.get("required") == ["course_code"]

    r = create(
        tools=[TOOL],
        messages=[{"role": "user", "content": "Which Data Structures (CSC 211) sections still have seats?"}],
    )
    warn(r.stop_reason == "tool_use", f"stop_reason={r.stop_reason}")
    calls = [b for b in r.content if b.type == "tool_use"]
    if not calls:
        ok("ex01  (function and schema are right)")
        return
    call = calls[0]
    warn(
        call.name == "find_open_sections" and "211" in call.input.get("course_code", ""),
        f"got {call.name}({call.input})",
    )
    ok(f"ex01  (model called {call.name}({call.input}))")


if __name__ == "__main__":
    check()
