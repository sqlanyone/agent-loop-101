"""Reference solution: sales-prospect research agent with an approval gate and retry policy."""

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import call_model

TOOLS = [
    {
        "name": "search_contacts",
        "description": (
            "Search the CRM for contacts. Filters are optional and ANDed. "
            "Prefer one well-filtered search over several broad ones."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "industry": {"type": "string"},
                "stage": {"type": "string", "enum": ["prospect", "customer"]},
                "min_days_since_contact": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "enrich_company",
        "description": (
            "Look up firmographics (size, funding, HQ, tech stack, news) by domain, e.g. 'acme.example'. "
            "Call once per company only when writing to someone there. If it fails, proceed without it."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"domain": {"type": "string"}},
            "required": ["domain"],
        },
    },
    {
        "name": "send_email",
        "description": (
            "Send a plain-text email to a CRM contact. `to` must come verbatim from search_contacts. "
            "A human reviews every send and may decline."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
        },
    },
]

TOOL_FUNCS = {
    "search_contacts": tools.search_contacts,
    "enrich_company": tools.enrich_company,
    "send_email": tools.send_email,
}

TRANSIENT = (tools.RateLimited,)
NEEDS_APPROVAL = {"send_email"}


def execute_tool(name, args, retries=2):
    func = TOOL_FUNCS.get(name)
    if func is None:
        return f"Unknown tool: {name}", True
    for attempt in range(retries + 1):
        try:
            return json.dumps(func(**args)), False
        except TRANSIENT as exc:
            if attempt == retries:
                return f"{type(exc).__name__}: {exc} (gave up after {retries} retries)", True
            print(f"  [retrying in code] {name}({json.dumps(args)}) -> {type(exc).__name__}: {exc}")
            time.sleep(0.2 * (attempt + 1))
        except Exception as exc:
            return f"{type(exc).__name__}: {exc}", True
    return "Unreachable", True


def ask_approval(name, args):
    mode = os.environ.get("AUTO_APPROVE", "").lower()
    if mode in ("yes", "y"):
        return True
    if mode in ("no", "n"):
        return False
    print(f"\n>>> APPROVAL NEEDED: {name}")
    print(json.dumps(args, indent=2))
    return input(">>> send? [y/N] ").strip().lower() in ("y", "yes")


SYSTEM = """You are a sales research assistant for a data-pipeline observability product.

Process:
1. Search contacts with filters (search_contacts).
2. Enrich a company once, only when you are about to write to someone there.
3. Draft concise plain-text emails (3-5 sentences, one concrete fact from CRM/enrichment, clear ask).
4. Send via send_email. If a human declines, do not resend or rephrase — move on and note it.
5. Never invent an email address if a contact has email=null; report them as skipped."""

MAX_TURNS = 20


def run_agent(user_input):
    messages = [{"role": "user", "content": user_input}]
    for _turn in range(1, MAX_TURNS + 1):
        response = call_model(messages, tools=TOOLS, system=SYSTEM)
        if response.stop_reason not in ("tool_use", "end_turn"):
            print(f"stopped: {response.stop_reason}")
            return messages
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "end_turn":
            return messages
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            if block.name in NEEDS_APPROVAL and not ask_approval(block.name, block.input):
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": (
                            "DECLINED by human reviewer. Do not resend or rephrase this email; "
                            "continue with the rest of the task."
                        ),
                    }
                )
                continue
            content, is_error = execute_tool(block.name, block.input)
            result = {"type": "tool_result", "tool_use_id": block.id, "content": content}
            if is_error:
                result["is_error"] = True
            tool_results.append(result)
        messages.append({"role": "user", "content": tool_results})
    print("stopped: MAX_TURNS reached")
    return messages
