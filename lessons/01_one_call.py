"""LESSON 01 - One call to the Messages API. Look at everything that comes back.

    uv run python lessons/01_one_call.py

Everything an agent does is built out of this single request/response.
Works with either Fireworks AI (FIREWORKS_API_KEY) or Anthropic (ANTHROPIC_API_KEY) in .env.
"""

from agent_loop_101.client import create_message, make_client, token_usage

client, cfg = make_client()
print(f"provider={cfg.provider}  model={cfg.main_model}\n")

response = create_message(
    client,
    cfg,
    max_tokens=1024,
    # system prompt: standing instructions for the whole conversation, sent separately from messages
    system="You are a college course advisor. Be brief.",
    messages=[
        {"role": "user", "content": "In one sentence: why take Data Structures before Algorithms?"},
    ],
    show_thinking=True,
)

print("id          ", response.id)
print("model       ", response.model)
# stop_reason: the API's one-word answer to "why did the model stop?"
print("stop_reason ", response.stop_reason)  # end_turn here. Later: tool_use, max_tokens, refusal
# tokens: the unit the model reads and bills by, roughly three quarters of a word.
# Input is reported in THREE fields: input_tokens (not cached), cache_read_input_tokens, and
# cache_creation_input_tokens. The model read all three, so add them up (token_usage does this).
used = token_usage(response.usage)
print("usage       ", used.context, "in /", used.output, "out tokens")
print(
    "  input split",
    f"{used.uncached} uncached + {used.cache_read} read from cache + {used.cache_write} written to cache",
)
print()

# content is a LIST of blocks, not a string. Always check block.type.
for i, block in enumerate(response.content):
    if block.type == "thinking":
        print(f"content[{i}] thinking  ->", getattr(block, "thinking", "") or "(empty)")
    elif block.type == "text":
        print(f"content[{i}] text      ->", block.text)
    else:
        print(f"content[{i}] {block.type}")

print("\n--- the raw JSON (this is all there is) ---")
print(response.to_json(indent=2))

# TRY:
#   1. Set max_tokens=20. Notice stop_reason becomes "max_tokens": the reply was cut off, not
#      finished. The text stops mid-sentence, or there is no text block at all, because a model
#      that thinks first can spend all 20 tokens on thinking. (A loop must check for this; lesson
#      04 shows how.)
#   2. Remove the system prompt. How does the answer change?
#   3. On Anthropic, set ANTHROPIC_EFFORT=high in .env. Does a thinking block appear?
