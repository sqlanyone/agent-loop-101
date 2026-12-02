"""Shared helpers for the labs: dual-provider model wrapper, transcript printer, and run stats.

    from common import call_model
    response = call_model(messages, tools=TOOLS, system=SYSTEM)

Works with either Fireworks AI (FIREWORKS_API_KEY) or Anthropic (ANTHROPIC_API_KEY) in .env.
"""

import json
import time
from dataclasses import dataclass, field

from agent_loop_101.client import create_message, make_client, token_usage
from agent_loop_101.judge import Verdict, judge_answer
from agent_loop_101.trace_html import TurnRecord

client, cfg = make_client()
MODEL = cfg.main_model
SCOUT_MODEL = cfg.scout_model
MAX_TOKENS = 4096


@dataclass
class RunStats:
    """Totals for one run.

    `input_tokens` counts ALL input the model read: uncached input + cache reads + cache writes.
    The API reports those three numbers in separate fields; `usage.input_tokens` alone is only the
    uncached part, so it shrinks to almost nothing once the prompt cache starts to hit.
    """

    turns: int = 0
    input_tokens: int = 0
    uncached_input_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0
    tool_calls: int = 0
    est_cost_usd: float = 0.0
    records: list[TurnRecord] = field(default_factory=list)

    def reset(self) -> None:
        self.turns = 0
        self.input_tokens = 0
        self.uncached_input_tokens = 0
        self.cache_read_tokens = 0
        self.cache_write_tokens = 0
        self.output_tokens = 0
        self.tool_calls = 0
        self.est_cost_usd = 0.0
        self.records.clear()


RUN_STATS = RunStats()


def call_model(messages, tools=None, system=None, *, model=None, max_tokens=MAX_TOKENS):
    """One request to the Messages API. Returns the raw Message object and records usage stats."""
    chosen_model = model or MODEL
    started = time.time()
    response = create_message(
        client,
        cfg,
        model=chosen_model,
        max_tokens=max_tokens,
        system=system,
        tools=tools,
        messages=messages,
        cache=True,
        show_thinking=True,
    )
    elapsed = time.time() - started
    used = token_usage(response.usage)
    called = [b.name for b in response.content if getattr(b, "type", None) == "tool_use"]
    record = TurnRecord.from_usage(
        RUN_STATS.turns + 1,
        "agent",
        chosen_model,
        response.stop_reason or "unknown",
        used,
        latency_s=elapsed,
        tools_called=called,
    )
    RUN_STATS.turns += 1
    RUN_STATS.input_tokens += used.context
    RUN_STATS.uncached_input_tokens += used.uncached
    RUN_STATS.cache_read_tokens += used.cache_read
    RUN_STATS.cache_write_tokens += used.cache_write
    RUN_STATS.output_tokens += used.output
    RUN_STATS.tool_calls += len(called)
    RUN_STATS.est_cost_usd += record.cost_usd
    RUN_STATS.records.append(record)
    return response


def judge(question, answer, expectation) -> Verdict:
    """Grade an answer by meaning with the scout model. Not counted in RUN_STATS."""
    return judge_answer(client, cfg, question=question, answer=answer, expectation=expectation)


# ---------------------------------------------------------------------------
# Transcript printing (handles both plain dicts and SDK block objects)
# ---------------------------------------------------------------------------


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _short(text, limit=600):
    text = str(text)
    return text if len(text) <= limit else text[:limit] + f"... [{len(text) - limit} more chars]"


def _print_block(block, indent="    "):
    btype = _get(block, "type")
    if btype == "text":
        print(f"{indent}[text] {_short(_get(block, 'text'))}")
    elif btype == "thinking":
        t = (_get(block, "thinking") or "").strip()
        if t:
            print(f"{indent}[thinking] {_short(t, 300)}")
    elif btype == "redacted_thinking":
        print(f"{indent}[redacted_thinking]")
    elif btype == "tool_use":
        args = json.dumps(_get(block, "input"), ensure_ascii=False)
        print(f"{indent}[tool_use] {_get(block, 'name')}({_short(args, 400)})  id={_get(block, 'id')}")
    elif btype == "tool_result":
        content = _get(block, "content")
        if isinstance(content, list):
            content = " ".join(str(_get(c, "text", c)) for c in content)
        flag = " is_error=True" if _get(block, "is_error") else ""
        print(f"{indent}[tool_result{flag}] id={_get(block, 'tool_use_id')} -> {_short(content)}")
    else:
        print(f"{indent}[{btype}] {_short(block)}")


def print_transcript(messages):
    print("=" * 78)
    for i, msg in enumerate(messages):
        role = _get(msg, "role")
        content = _get(msg, "content")
        print(f"--- {i:02d} {role} ---")
        if isinstance(content, str):
            print(f"    {_short(content)}")
        else:
            for block in content:
                _print_block(block)
    print("=" * 78)
    print(
        f"  Stats: {RUN_STATS.turns} turn(s) · {RUN_STATS.tool_calls} tool call(s) · "
        f"{RUN_STATS.input_tokens:,} in ({RUN_STATS.cache_read_tokens:,} from cache) / "
        f"{RUN_STATS.output_tokens:,} out · ~${RUN_STATS.est_cost_usd:.4f}"
    )


def final_text(messages):
    """Text of the last assistant message, or '' if none."""
    for msg in reversed(messages):
        if _get(msg, "role") == "assistant":
            content = _get(msg, "content")
            if isinstance(content, str):
                return content
            return "\n".join(_get(b, "text") for b in content if _get(b, "type") == "text")
    return ""
