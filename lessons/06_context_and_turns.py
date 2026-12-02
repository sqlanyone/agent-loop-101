"""LESSON 06 - Context window growth, lossy compaction, and durable notes.

    uv run python lessons/06_context_and_turns.py

Every call resends the whole conversation, so input tokens climb on every turn.
Eventually you must shrink what you send. This lesson shows:
  1. Watching input tokens grow across a 4-turn advising session (works on Fireworks & Anthropic).
  2. Compacting by summarizing into a fresh conversation — and seeing the classic trap:
     summaries are LOSSY (if a fact like course credits gets dropped, later math breaks).
  3. The fix: keep durable facts in structured notes (outside the transcript) instead of relying
     on lossy summaries alone.
"""

import json
import time

from agent_loop_101.catalog import CAMPUS_FUNCTIONS, CAMPUS_SCHEMAS
from agent_loop_101.client import create_message, make_client, token_usage
from agent_loop_101.trace_html import TurnRecord, write_trace_report

client, cfg = make_client()

SYSTEM = (
    "You are a course advisor at Gotham College, a fictional school. "
    "Use tools for every catalog fact and GPA calculation. Be brief."
)
TOOL_NAMES = ["search_courses", "get_course", "check_prerequisites", "find_schedule_conflicts", "calculate_gpa"]
TOOLS = [CAMPUS_SCHEMAS[n] for n in TOOL_NAMES]

SUMMARIZER_SYSTEM = (
    "Summarize the conversation in at most 50 words: state the student's name, "
    "the courses they are considering, and their scheduling constraint."
)

TRACE: list[TurnRecord] = []


def run_turn(messages: list[dict], user_text: str, label: str) -> tuple[str, int]:
    """Append one human message, run tools until end_turn, return (final_text, peak_input_tokens)."""
    messages.append({"role": "user", "content": user_text})
    peak_in = 0
    for _ in range(8):
        started = time.time()
        resp = create_message(client, cfg, max_tokens=2048, system=SYSTEM, tools=TOOLS, messages=messages, cache=True)
        elapsed = time.time() - started
        # The context size is ALL input: uncached + read from cache + written to cache.
        # usage.input_tokens alone is only the uncached part, and it shrinks once the cache hits.
        used = token_usage(resp.usage)
        peak_in = max(peak_in, used.context)
        called = [b.name for b in resp.content if b.type == "tool_use"]
        TRACE.append(
            TurnRecord.from_usage(
                len(TRACE) + 1,
                label,
                cfg.main_model,
                resp.stop_reason or "unknown",
                used,
                latency_s=elapsed,
                tools_called=called,
            )
        )
        if resp.stop_reason not in ("tool_use", "end_turn"):
            return f"(stopped: {resp.stop_reason})", peak_in
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "end_turn":
            return "".join(b.text for b in resp.content if b.type == "text"), peak_in
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                try:
                    out = json.dumps(CAMPUS_FUNCTIONS[b.name](**b.input))
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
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
    return "(stopped: max turns)", peak_in


def transcript_to_text(messages: list[dict]) -> str:
    lines: list[str] = []
    for m in messages:
        role = m["role"]
        content = m["content"]
        if isinstance(content, str):
            lines.append(f"{role}: {content}")
        else:
            parts = []
            for b in content:
                btype = b["type"] if isinstance(b, dict) else b.type
                if btype == "text":
                    parts.append(b["text"] if isinstance(b, dict) else b.text)
                elif btype == "tool_use":
                    name = b["name"] if isinstance(b, dict) else b.name
                    parts.append(f"[called {name}]")
                elif btype == "tool_result":
                    parts.append("[tool_result]")
            lines.append(f"{role}: {' '.join(parts)}")
    return "\n".join(lines)


conversation: list[dict] = []
turns = [
    "I'm Ana, a CS major. I finished CSC 111 (A, 4 credits) and MTH 231 (B+, 3 credits).",
    "What sections does CSC 211 have?",
    "And CSC 212? I can't do Fridays.",
    "Would CSC 211-02 and CSC 212-01 conflict?",
]

sizes: list[int] = []
for i, text in enumerate(turns, 1):
    print(f"\n[Turn {i}] HUMAN: {text}")
    reply, peak = run_turn(conversation, text, f"turn-{i}")
    sizes.append(peak)
    print(f"          AI: {reply}")

print("\n──── peak input tokens sent during each turn ────")
for i, n in enumerate(sizes, 1):
    print(f"  turn {i}: {n:>6,} tokens  " + "█" * max(1, n // 200))
cached_total = sum(t.cache_read_tokens for t in TRACE)
print(
    f"  ({cached_total:,} of the input tokens were read from the prompt cache. Cached tokens are cheaper,\n"
    "   but they still fill the context window: the model reads every one of them.)"
)

# Now compact: summarize into a brand-new messages list
summary_resp = create_message(
    client,
    cfg,
    max_tokens=512,
    system=SUMMARIZER_SYSTEM,
    messages=[{"role": "user", "content": transcript_to_text(conversation)}],
)
summary = "".join(b.text for b in summary_resp.content if b.type == "text").strip()
print("\n──── compacted summary (starts a fresh conversation) ────\n" + summary)

compacted: list[dict] = [
    {"role": "user", "content": f"Summary of our earlier conversation:\n{summary}"},
    {"role": "assistant", "content": "Got it — I have the context. How can I help next?"},
]
followup = "Remind me: which sections did we settle on, and what's my GPA so far?"
print(f"\n[After compaction] HUMAN: {followup}")
reply_after, after_tokens = run_turn(compacted, followup, "compacted")
print(f"                   AI: {reply_after}")
print(f"\n  before compaction: {sizes[-1]:,} input tokens  →  after compaction: {after_tokens:,} input tokens")

# Step 3: Now keep durable facts in a small structured note alongside the prose summary.
# In a real agent your code updates this record automatically from tool results; here it is
# written by hand so you can compare prose-only compaction against structured notes directly.
STUDENT_NOTES = {
    "student": "Ana",
    "major": "CS",
    "completed_courses": [
        {"course": "CSC 111", "grade": "A", "credits": 4},
        {"course": "MTH 231", "grade": "B+", "credits": 3},
    ],
    "constraints": ["no Fridays"],
}
with_notes: list[dict] = [
    {
        "role": "user",
        "content": (
            f"Summary of our earlier conversation:\n{summary}\n\n"
            f"Durable student notes (authoritative JSON):\n{json.dumps(STUDENT_NOTES, indent=2)}"
        ),
    },
    {"role": "assistant", "content": "Got it — I have both the summary and the structured student notes."},
]
print(f"\n[Compaction + durable notes] HUMAN: {followup}")
reply_notes, notes_tokens = run_turn(with_notes, followup, "compacted+notes")
print(f"                             AI: {reply_notes}")
print(f"\n  compacted + durable notes: {notes_tokens:,} input tokens (structured facts stay intact)")

slug = "lesson06-context-and-turns"
report = write_trace_report(
    slug,
    "Lesson 06 · Context Growth & Compaction",
    "Watching input tokens climb across 4 turns, then compacting with and without durable notes.",
    TRACE,
    notes=[
        "Compare `compacted` (prose summary only) against `compacted+notes` (summary + structured JSON).",
        "Summaries are lossy on purpose: durable facts belong in structured notes, not prose summaries alone.",
    ],
)
print(f"\nHTML trace saved -> {report}  (http://127.0.0.1:8765/reports/{slug}.html via `make explain`)")
