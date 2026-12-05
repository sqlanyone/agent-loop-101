"""LESSON 08 - Structured output. When code reads the answer, give the answer a shape.

    uv run python lessons/08_structured_output.py

A person can read a paragraph. A database, a form, or an `if` statement cannot. When code is the
reader, send a JSON schema with the request. The reply comes back as JSON in that shape.

One student email, four steps:
  1. Prose. Fine for a person, no use to code.
  2. A shape. The same call plus a schema. Check stop_reason, parse the JSON, then check the VALUES.
  3. A required field forces an answer. Let the model answer "not in the text" (null), or it invents one.
  4. The same schema as a tool inside the loop. A tool call is the model filling in your schema.

The schema guarantees the SHAPE: the keys, the types, the allowed words.
It does not guarantee that the values are true. Your code checks those.
"""

import json

from agent_loop_101.client import create_message, make_client

client, cfg = make_client()
print(f"provider={cfg.provider}  model={cfg.main_model}")

SYSTEM = "You work in the registrar's office at Gotham College, a fictional school. Be brief."

EMAIL = (
    "I took Intro to Statistics (MAT 150) at Metropolis Community College last spring, "
    "3 credits, and got a B. Can it transfer?"
)
EMAIL_WITHOUT_A_GRADE = (
    "I took Intro to Statistics (MAT 150) at Metropolis Community College last spring, 3 credits. Can it transfer?"
)

GRADES = ["A", "B", "C", "D", "F", "P"]


def transfer_schema(grade: dict) -> dict:
    """The shape of one transfer-credit request. `grade` is passed in so step 3 can compare two versions."""
    return {
        "type": "object",
        "properties": {
            "course_code": {"type": "string", "description": "Course code as the student wrote it, e.g. MAT 150."},
            "credits": {"type": "number"},
            "grade": grade,
            "from_school": {"type": "string"},
        },
        "required": ["course_code", "credits", "grade", "from_school"],  # every key, every time
        "additionalProperties": False,  # and no keys you did not ask for
    }


# An enum is a closed list: the model cannot write a grade that is not in it.
GRADE_REQUIRED = {"type": "string", "enum": GRADES}
# anyOf adds one more allowed answer, null, which here means "the email does not say".
GRADE_OR_NULL = {"anyOf": [{"type": "string", "enum": GRADES}, {"type": "null"}]}


def read_json(response) -> dict | None:
    """The reply is complete JSON only if the model finished. Check stop_reason before you parse."""
    if response.stop_reason != "end_turn":
        print(f"   stopped: {response.stop_reason} (cut off or declined, so there is no complete JSON to read)")
        return None
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return json.loads(text) if text else None


def problems(credit: dict) -> list[str]:
    """Checks a schema cannot make. The schema fixed the shape; code checks the values."""
    found = []
    if not 0 < credit["credits"] <= 6:
        found.append(f"credits must be between 0 and 6, got {credit['credits']}")
    if not credit["from_school"].strip():
        found.append("from_school is empty")
    return found


# ---------------------------------------------------------------- 1. prose: a person can read this
print("\n1) No schema: the model answers in prose")
r = create_message(client, cfg, max_tokens=4096, system=SYSTEM, messages=[{"role": "user", "content": EMAIL}])
print("  ", "".join(b.text for b in r.content if b.type == "text").strip().replace("\n", "\n   "))
print("   ^ A person can read this. Code that needs the number of credits cannot.")

# ---------------------------------------------------------------- 2. a shape: code can store this
print("\n2) Same email, plus a schema: the reply is JSON in that shape")
r = create_message(
    client,
    cfg,
    max_tokens=4096,
    system=SYSTEM,
    messages=[{"role": "user", "content": EMAIL}],
    output_schema=transfer_schema(GRADE_OR_NULL),  # the only new argument
)
credit = read_json(r)
if credit is not None:
    print("  ", json.dumps(credit))
    print(f"   credit['credits'] + 1 = {credit['credits'] + 1}   <- a number, not text. No regex needed.")
    print(f"   value checks in code: {problems(credit) or 'none failed'}")

# ---------------------------------------------------------------- 3. a required field forces an answer
print("\n3) An email that does not state a grade")
for label, grade in [("grade must be one of A-P", GRADE_REQUIRED), ("grade may be null", GRADE_OR_NULL)]:
    r = create_message(
        client,
        cfg,
        max_tokens=4096,
        system=SYSTEM,
        messages=[{"role": "user", "content": EMAIL_WITHOUT_A_GRADE}],
        output_schema=transfer_schema(grade),
    )
    credit = read_json(r)
    if credit is not None:
        print(f"   {label:<26} -> grade = {json.dumps(credit['grade'])}")
print("   ^ The email never states a grade. In the first run the schema left the model no way to say")
print("     so, and the grade it wrote is not in the text. Allowing null gives it an honest answer.")

# ---------------------------------------------------------------- 4. the same schema, as a tool in the loop
print("\n4) The same schema as a tool: the loop stores the row, then the model answers the student")
RECORDS: list[dict] = []  # stands in for the registrar's database

TOOLS = [
    {
        "name": "record_transfer_credit",
        "description": "Record one transfer-credit request for review. Returns its reference number.",
        "input_schema": transfer_schema(GRADE_OR_NULL),  # a tool's input is a schema, too
    }
]


def record_transfer_credit(**credit) -> dict:
    found = problems(credit)
    if found:
        raise ValueError("; ".join(found))  # the model reads this and can correct the call
    RECORDS.append(credit)
    return {"recorded": True, "id": f"TC-{1041 + len(RECORDS)}"}


messages: list[dict] = [{"role": "user", "content": EMAIL}]
for turn in range(1, 6):  # lesson 04's loop, unchanged
    r = create_message(
        client,
        cfg,
        max_tokens=4096,
        system=SYSTEM + " Record every transfer-credit request with the tool, then give the student its reference.",
        tools=TOOLS,
        messages=messages,
    )
    print(f"   [turn {turn}] stop_reason={r.stop_reason}")
    if r.stop_reason not in ("tool_use", "end_turn"):
        break
    messages.append({"role": "assistant", "content": r.content})
    if r.stop_reason == "end_turn":
        print("   FINAL:", "".join(b.text for b in r.content if b.type == "text").strip().replace("\n", "\n          "))
        break
    results = []
    for block in r.content:
        if block.type == "tool_use":
            print(f"   tool_use: {block.name}({json.dumps(block.input)})")
            try:
                result = {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(record_transfer_credit(**block.input)),
                }
            except Exception as exc:
                result = {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"{type(exc).__name__}: {exc}",
                    "is_error": True,
                }
            results.append(result)
    messages.append({"role": "user", "content": results})

print(f"   stored rows: {RECORDS}")
if not RECORDS:
    # The model chooses whether to call a tool. A sentence that says "I recorded it" is not a record.
    print("   Nothing was stored: the model replied without calling the tool. Trust the stored row, not the sentence.")
    print("   (The model decides this on each run. Run the lesson again to see the tool call.)")

# Which one to use:
#   - The whole job is one call (extract, classify, check): send a schema for the reply (step 2).
#   - The data turns up in the middle of an agent's work: make it a tool's input (step 4).
#   - A person reads the answer: plain prose (step 1). Not every reply needs a shape.
#
# TRY:
#   1. Add "minimum": 10 to credits in the schema and run step 2 again (the email says 3 credits).
#      Some providers reject a number limit. Others enforce it, and then the model must write 10.
#      A schema can only force a legal value. Code can reject a wrong one, which is why limits like
#      this live in `problems()`.
#   2. Set max_tokens=20 in step 2. What does read_json() print, and why must it not call json.loads?
#   3. Add a key the email cannot answer, such as "semester_gpa". Make it required, then make it
#      nullable. Compare what the model writes each time.
#   4. Remove "additionalProperties": False. Does your provider still accept the schema?
#
# Two things you will meet elsewhere:
#   - The Anthropic SDK has `client.messages.parse(..., output_format=YourPydanticClass)`. It builds this
#     same schema from a Python class and checks the reply for you. Here the schema is written by hand
#     so you can see every part of it.
#   - A tool can carry `"strict": True` to hold its arguments to the schema. Support differs by provider
#     and model, so test it on yours before you rely on it.
