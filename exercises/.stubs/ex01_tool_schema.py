"""EX01 - Write a tool: the Python function AND the schema the model reads.  (≈10 min)

Write `find_open_sections(course_code)`: return only the sections of a course that
still have seats > 0, as a list of {"id", "days", "start", "end", "seats"}.
Use catalog.get_course(code) to get the course (it raises KeyError if unknown — let it).
Tip: each item in `catalog.get_course(code)["sections"]` also has `"instructor"` — keep only the 5 keys above.

Then write TOOL, the schema for it:
  - name "find_open_sections"
  - a description (>= 40 chars) that tells the model WHEN to use it
  - input_schema: an object with a required string property "course_code"

Run:  uv run python exercises/ex01_tool_schema.py
"""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from _common import catalog, create, ok, warn

# ---- your code below -------------------------------------------------------


def find_open_sections(course_code): ...  # use catalog.get_course(course_code), keep sections with seats > 0


TOOL = {
    # "name": ...,
    # "description": ...,
    # "input_schema": {...},
}

# ---- self-check ------------------------------------------------------------


def check():
    got = find_open_sections("CSC 211")
    assert [s["id"] for s in got] == ["CSC 211-02"], f"CSC 211-01 is full; expected only CSC 211-02, got {got}"
    assert set(got[0]) == {"id", "days", "start", "end", "seats"}, f"keys: {set(got[0])}"
    try:
        find_open_sections("CSC 999")
        raise AssertionError("unknown course should raise KeyError")
    except KeyError:
        pass

    assert TOOL.get("name") == "find_open_sections", "name"
    assert len(TOOL.get("description", "")) >= 40, "description too short: tell the model WHEN to use it"
    schema = TOOL.get("input_schema", {})
    assert schema.get("type") == "object", "input_schema.type must be 'object'"
    assert schema.get("properties", {}).get("course_code", {}).get("type") == "string", "course_code: string"
    assert schema.get("required") == ["course_code"], "required must be ['course_code']"

    # Everything above checks YOUR code. Below, the model decides, so a surprise is only a note.
    question = "Which Data Structures (CSC 211) sections still have seats?"
    r = create(tools=[TOOL], messages=[{"role": "user", "content": question}])
    warn(
        r.stop_reason == "tool_use",
        f"the model didn't ask for your tool (stop_reason={r.stop_reason}); does the description say WHEN to use it?",
    )
    calls = [b for b in r.content if b.type == "tool_use"]
    if not calls:
        ok("ex01  (function and schema are right; the model answered without the tool this time)")
        return
    call = calls[0]
    warn(
        call.name == "find_open_sections" and "211" in call.input.get("course_code", ""),
        f"expected find_open_sections with course_code 'CSC 211', got {call.name}({call.input})",
    )
    ok(f"ex01  (model called {call.name}({call.input}))")


if __name__ == "__main__":
    check()
