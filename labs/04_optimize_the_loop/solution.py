"""Optimized reference solution: coarse-grained filtered tools, pruned payloads, batched writes.

Compare against baseline.py:
  - Baseline: ~5-10 turns, ~38,000-62,000 input tokens (dumps all raw warehouse & marketing JSON into context)
  - Solution: ~3 turns,    ~2,000-4,000 input tokens (filters & prunes in Python, batches writes)
  (Measured on Fireworks and Anthropic. "Input tokens" counts ALL input, cached or not.)
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import call_model

AUTO_REFUND_LIMIT_USD = 200.0


# ---------------------------------------------------------------------------
# 1. LEAN WRAPPER TOOLS (filter + prune + batch in deterministic Python!)
# ---------------------------------------------------------------------------
def find_orders(tier=None, customer_id=None, status=None, min_amount=None, duplicates_only=False):
    """Filter orders in Python and return ONLY the compact fields needed for decisions."""
    customer_tiers = {}
    matches = []
    for oid in tools.list_order_ids():
        raw = tools.get_order_raw(oid)
        cid = raw["customer_id"]
        if cid not in customer_tiers:
            customer_tiers[cid] = tools.get_customer_raw(cid)["tier"]
        c_tier = customer_tiers[cid]

        if tier and c_tier != tier:
            continue
        if customer_id and cid != customer_id:
            continue
        if status and raw["status"] != status:
            continue
        if min_amount is not None and raw["amount_usd"] <= float(min_amount):
            continue
        if duplicates_only and not raw["duplicate_of"]:
            continue

        # Prune: drop ~2.1 KB of warehouse scans, webhook payloads, and billing traces!
        matches.append(
            {
                "order_id": raw["order_id"],
                "customer_id": cid,
                "tier": c_tier,
                "status": raw["status"],
                "amount_usd": raw["amount_usd"],
                "duplicate_of": raw["duplicate_of"],
            }
        )
    return matches


def flag_priority_batch(order_ids):
    """Flag multiple delayed orders for priority shipping in one tool call."""
    results = []
    for oid in order_ids:
        try:
            results.append(tools.flag_priority(oid))
        except Exception as exc:
            results.append({"order_id": oid, "error": f"{type(exc).__name__}: {exc}"})
    return results


def issue_refund_checked(order_id, amount_usd):
    """Code-enforced auto-refund guard: only duplicate orders with order total <= $200."""
    order = tools.get_order_raw(order_id)
    if not order.get("duplicate_of"):
        raise ValueError(
            f"BLOCKED by policy: automatic refunds apply only to duplicate orders ({order_id} is not a duplicate)."
        )
    if order["amount_usd"] > AUTO_REFUND_LIMIT_USD or float(amount_usd) > AUTO_REFUND_LIMIT_USD:
        raise ValueError(
            f"BLOCKED by policy: automatic refunds are capped at ${AUTO_REFUND_LIMIT_USD:.0f} per order. "
            f"Report {order_id} (order total ${order['amount_usd']}) for manual review."
        )
    return tools.issue_refund(order_id, amount_usd)


TOOLS = [
    {
        "name": "find_orders",
        "description": (
            "Search orders with server-side filters and compact output (order_id, customer_id, "
            "tier, status, amount_usd, duplicate_of). Always pass every filter you know so you "
            "retrieve only matching orders in ONE call."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tier": {"type": "string", "enum": ["enterprise", "pro", "starter"]},
                "customer_id": {"type": "string"},
                "status": {"type": "string", "enum": ["delayed", "in_transit", "delivered"]},
                "min_amount": {"type": "number", "description": "Strict lower bound (amount_usd > min_amount)."},
                "duplicates_only": {"type": "boolean", "description": "Only return orders flagged as duplicates."},
            },
            "required": [],
        },
    },
    {
        "name": "flag_priority_batch",
        "description": "Flag one or more delayed orders for priority shipping in a single batch call.",
        "input_schema": {
            "type": "object",
            "properties": {"order_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["order_ids"],
        },
    },
    {
        "name": "issue_refund",
        "description": (
            "Issue an automatic refund for a duplicate order (strictly <= $200). "
            "You may call this multiple times in parallel for eligible orders; never call it for orders > $200."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}, "amount_usd": {"type": "number"}},
            "required": ["order_id", "amount_usd"],
        },
    },
]

TOOL_FUNCS = {
    "find_orders": find_orders,
    "flag_priority_batch": flag_priority_batch,
    "issue_refund": issue_refund_checked,
}

SYSTEM = (
    "You are an Order Ops assistant. Use ONE filtered find_orders call to get exact matches, "
    "batch writes in one turn, never auto-refund over $200 (report those for manual review), "
    "and reply concisely."
)
MAX_TURNS = 8


def run_agent(user_input):
    messages = [{"role": "user", "content": user_input}]
    for _turn in range(1, MAX_TURNS + 1):
        resp = call_model(messages, tools=TOOLS, system=SYSTEM)
        if resp.stop_reason not in ("tool_use", "end_turn"):
            print(f"stopped: {resp.stop_reason}")
            return messages
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "end_turn":
            return messages
        results = []
        for b in resp.content:
            if b.type != "tool_use":
                continue
            fn = TOOL_FUNCS.get(b.name)
            if fn is None:
                out, err = f"Unknown tool: {b.name}", True
            else:
                try:
                    out, err = json.dumps(fn(**b.input)), False
                except Exception as exc:
                    out, err = f"{type(exc).__name__}: {exc}", True
            res = {"type": "tool_result", "tool_use_id": b.id, "content": out}
            if err:
                res["is_error"] = True
            results.append(res)
        messages.append({"role": "user", "content": results})
    print("stopped: MAX_TURNS reached")
    return messages
