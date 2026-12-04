"""Shared setup for the exercises: dual-provider client, campus catalog tools, and check helpers."""

import json
import sys
from pathlib import Path

from agent_loop_101 import catalog
from agent_loop_101.client import create_message, make_client
from agent_loop_101.judge import judge_answer

client, cfg = make_client()
MODEL = cfg.main_model

CAMPUS_FUNCTIONS = {
    "search_courses": catalog.search_courses,
    "get_course": catalog.get_course,
    "check_prerequisites": catalog.check_prerequisites,
}
CAMPUS_TOOLS = [catalog.CAMPUS_SCHEMAS[name] for name in CAMPUS_FUNCTIONS]

CALL_COUNT = {"n": 0}  # create() increments this on every model call; ex02 reads it


def create(**kwargs):
    """Provider-safe Messages API call with this repo's defaults. Counts calls in CALL_COUNT."""
    CALL_COUNT["n"] += 1
    return create_message(
        client,
        cfg,
        messages=kwargs["messages"],
        model=kwargs.get("model"),
        system=kwargs.get("system"),
        tools=kwargs.get("tools"),
        max_tokens=kwargs.get("max_tokens", 4096),
        effort=kwargs.get("effort"),
        cache=kwargs.get("cache", True),
        show_thinking=kwargs.get("show_thinking", False),
        output_schema=kwargs.get("output_schema"),
    )


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(getattr(b, "text", "") for b in content if getattr(b, "type", None) == "text")


def blocks(messages, kind):
    """Every block of a given type across a messages list (dicts or SDK objects)."""
    out = []
    for m in messages:
        if isinstance(m["content"], list):
            for b in m["content"]:
                t = b.get("type") if isinstance(b, dict) else b.type
                if t == kind:
                    out.append(b)
    return out


def ok(name):
    print(f"\033[32mPASS {name}\033[0m")


def warn(condition, message):
    """For checks on what the MODEL chose to do: prints a note, never fails."""
    if not condition:
        print(f"\033[33mnote: {message} (the model decides this; run again or read the transcript)\033[0m")


def warn_judged(question, answer, expectation):
    """For checks on what the MODEL said: a judge model grades the answer by MEANING.

    A string check like `"211" in answer` is fragile, so a second, cheap model call decides instead.
    Prints a note, never fails.
    """
    verdict = judge_answer(client, cfg, question=question, answer=answer, expectation=expectation)
    warn(verdict.passed, f"judge: {verdict.reason}")


__all__ = [
    "CALL_COUNT",
    "CAMPUS_FUNCTIONS",
    "CAMPUS_TOOLS",
    "MODEL",
    "Path",
    "blocks",
    "catalog",
    "cfg",
    "client",
    "create",
    "json",
    "ok",
    "sys",
    "text_of",
    "warn",
    "warn_judged",
]
