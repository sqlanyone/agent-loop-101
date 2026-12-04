"""Live smoke tests: real calls to the provider configured in .env (a few cents per run).

Run: `make test-live` (or `uv run pytest -m live`). Switch provider with LLM_PROVIDER=fireworks|anthropic.
"""

from __future__ import annotations

import json

import pytest

from agent_loop_101.catalog import CAMPUS_FUNCTIONS, CAMPUS_SCHEMAS, get_syllabus
from agent_loop_101.client import MissingAPIKeyError, create_message, make_client, token_usage
from agent_loop_101.judge import judge_answer

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def llm():
    try:
        return make_client()
    except MissingAPIKeyError as exc:
        pytest.skip(f"no API key configured: {exc}")


def test_main_and_scout_models_reply(llm):
    client, cfg = llm
    for model in (cfg.main_model, cfg.scout_model):
        r = create_message(
            client, cfg, model=model, max_tokens=1024, messages=[{"role": "user", "content": "Reply with: ready"}]
        )
        text = "".join(b.text for b in r.content if b.type == "text").strip()
        assert r.stop_reason == "end_turn" and text, f"{model}: stop_reason={r.stop_reason}, text={text!r}"


def test_context_size_stays_the_same_when_the_cache_hits(llm):
    """Same request twice: the second call may hit the cache, but the model still reads the same input."""
    client, cfg = llm
    system = "You are a course advisor. Answer in one word.\n\n" + get_syllabus("CSC 348")
    request = {"role": "user", "content": "How many hours per week does this course take? Digits only."}
    sizes = []
    for _ in range(2):
        r = create_message(client, cfg, max_tokens=1024, system=system, messages=[request], cache=True)
        used = token_usage(r.usage)
        assert used.context == used.uncached + used.cache_read + used.cache_write
        sizes.append(used.context)
    assert sizes[0] > 1000, f"the syllabus alone is over 1,000 tokens; got {sizes}"
    assert abs(sizes[1] - sizes[0]) <= 0.05 * sizes[0], f"context size changed between identical calls: {sizes}"


def test_tool_loop_and_answer_by_meaning(llm):
    client, cfg = llm
    tools = [CAMPUS_SCHEMAS["check_prerequisites"], CAMPUS_SCHEMAS["get_course"]]
    question = "I finished CSC 111 and MTH 231. Can I take CSC 311? Use the tools."
    messages: list[dict] = [{"role": "user", "content": question}]
    used_tools: list[str] = []
    for _ in range(6):
        r = create_message(client, cfg, max_tokens=4096, tools=tools, messages=messages, cache=True)
        assert r.stop_reason in ("tool_use", "end_turn"), r.stop_reason
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason == "end_turn":
            break
        results = []
        for b in r.content:
            if b.type == "tool_use":
                used_tools.append(b.name)
                try:
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": b.id,
                            "content": json.dumps(CAMPUS_FUNCTIONS[b.name](**b.input)),
                        }
                    )
                except Exception as exc:
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": b.id,
                            "content": f"{type(exc).__name__}: {exc}",
                            "is_error": True,
                        }
                    )
        messages.append({"role": "user", "content": results})
    assert r.stop_reason == "end_turn", "the loop did not finish in 6 calls"
    assert "check_prerequisites" in used_tools, f"tools used: {used_tools}"
    answer = "".join(b.text for b in r.content if b.type == "text")
    verdict = judge_answer(
        client, cfg, question=question, answer=answer, expectation="Says no: CSC 211 is still missing."
    )
    assert verdict.passed, f"judge: {verdict.reason}\nanswer: {answer}"


def test_judge_accepts_a_paraphrase_and_rejects_a_wrong_answer(llm):
    client, cfg = llm
    question = "What is my GPA?"
    expectation = "States that the GPA is 3.57."
    good = judge_answer(client, cfg, question=question, answer="You're at roughly a 3.57 GPA.", expectation=expectation)
    bad = judge_answer(client, cfg, question=question, answer="Your GPA is 2.9.", expectation=expectation)
    assert good.passed, good.reason
    assert not bad.passed, bad.reason


def test_output_schema_returns_json_in_that_shape(llm):
    """Structured output: the reply parses as JSON, has exactly the schema's keys, and stays inside the enum."""
    client, cfg = llm
    schema = {
        "type": "object",
        "properties": {
            "queue": {"type": "string", "enum": ["financial_aid", "it_help"]},
            "student_id": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        },
        "required": ["queue", "student_id"],
        "additionalProperties": False,
    }
    r = create_message(
        client,
        cfg,
        max_tokens=4096,
        messages=[{"role": "user", "content": "I forgot my portal password and the reset link never arrives."}],
        output_schema=schema,
    )
    assert r.stop_reason == "end_turn", r.stop_reason
    row = json.loads(next(b.text for b in r.content if b.type == "text"))
    assert set(row) == {"queue", "student_id"}
    assert row["queue"] in ("financial_aid", "it_help")
    assert row["student_id"] is None or isinstance(row["student_id"], str)
