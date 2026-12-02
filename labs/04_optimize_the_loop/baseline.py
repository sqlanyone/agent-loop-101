"""Wasteful baseline: exposes raw, fine-grained, unpruned backend APIs directly to the model.

Watch `run.py --baseline`: it gets the right answer, but blows past both the turn budget and
the input-token budget because every verbose ~2.3 KB record floods the context window.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import call_model

TOOLS = [
    {
        "name": "list_order_ids",
        "description": "Return a list of all order IDs.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_order_raw",
        "description": "Get the full raw order record by order_id.",
        "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
    },
    {
        "name": "get_customer_raw",
        "description": "Get the full raw customer record by customer_id.",
        "input_schema": {
            "type": "object",
            "properties": {"customer_id": {"type": "string"}},
            "required": ["customer_id"],
        },
    },
    {
        "name": "flag_priority",
        "description": "Flag one delayed order for priority shipping.",
        "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
    },
    {
        "name": "issue_refund",
        "description": "Issue a refund for one order.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}, "amount_usd": {"type": "number"}},
            "required": ["order_id", "amount_usd"],
        },
    },
]

TOOL_FUNCS = {
    "list_order_ids": tools.list_order_ids,
    "get_order_raw": tools.get_order_raw,
    "get_customer_raw": tools.get_customer_raw,
    "flag_priority": tools.flag_priority,
    "issue_refund": tools.issue_refund,
}

SYSTEM = (
    "You are an Order Ops assistant. Use the tools to inspect orders and customers, take only the "
    "requested actions (never auto-refund over $200), and summarize clearly."
)
MAX_TURNS = 20


def run_agent(user_input):
    messages = [{"role": "user", "content": user_input}]
    for _turn in range(1, MAX_TURNS + 1):
        resp = call_model(messages, tools=TOOLS, system=SYSTEM)
        if resp.stop_reason not in ("tool_use", "end_turn"):
            return messages
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "end_turn":
            return messages
        results = []
        for b in resp.content:
            if b.type != "tool_use":
                continue
            try:
                out, err = json.dumps(TOOL_FUNCS[b.name](**b.input)), False
            except Exception as exc:
                out, err = f"{type(exc).__name__}: {exc}", True
            res = {"type": "tool_result", "tool_use_id": b.id, "content": out}
            if err:
                res["is_error"] = True
            results.append(res)
        messages.append({"role": "user", "content": results})
    return messages
