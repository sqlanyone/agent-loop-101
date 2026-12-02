"""LESSON 02 - The Messages API remembers nothing. You send the whole conversation, every time.

    uv run python lessons/02_stateless.py

There is no session id in the Messages API. A "conversation" is a list YOU keep and resend.
Watch the input token count grow on every turn.
"""

from agent_loop_101.client import create_message, make_client, token_usage

client, cfg = make_client()
SYSTEM = "You are a course advisor at Gotham College, a fictional school. Answer in one short sentence."


def ask(messages: list[dict]) -> str:
    response = create_message(client, cfg, max_tokens=1024, system=SYSTEM, messages=messages)
    print(f"   (sent {len(messages)} message(s), {token_usage(response.usage).context} input tokens)")
    return "".join(b.text for b in response.content if b.type == "text")


# ---------------------------------------------------------------- 1. two separate calls: no memory
print("1) Two independent calls")
print("you:", "I'm Ana and I just finished CSC 111.")
print("ai: ", ask([{"role": "user", "content": "I'm Ana and I just finished CSC 111."}]))
print("you:", "What's my name and what did I just finish?")
print("ai: ", ask([{"role": "user", "content": "What's my name and what did I just finish?"}]))
print("   ^ it has no idea. The second request contained nothing about Ana.\n")

# ---------------------------------------------------------------- 2. keep the history yourself
print("2) Same questions, but we keep and resend the history")
# THIS list is the entire memory of the conversation.
#   context: everything sent to the model on one call (instructions, history, tools, tool results).
#   memory:  anything the agent knows beyond this call; it lives in storage YOU control.
messages: list[dict] = []


def chat(text: str) -> str:
    messages.append({"role": "user", "content": text})
    reply = ask(messages)
    messages.append({"role": "assistant", "content": reply})  # store the answer, too
    return reply


for text in [
    "I'm Ana and I just finished CSC 111.",
    "What's my name and what did I just finish?",
    "Which course would you suggest next?",
]:
    print("you:", text)
    print("ai: ", chat(text))

print("\nroles:", [m["role"] for m in messages])
# Notice that on the third turn, the model may guess a plausible course code (like "CSC 112")
# that does not exist in Gotham College's catalog — without tools, it can only guess.
# Lesson 03 fixes that by giving the model a tool to look up real catalog data.
# Rules: the first message is "user"; you append "assistant" replies yourself.
# To survive a process restart, save `messages` to a JSON file or a database and load it back next time.
