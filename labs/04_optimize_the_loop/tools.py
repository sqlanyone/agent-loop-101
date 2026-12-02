"""Simulated Order Ops backend with realistic verbose payloads (in memory).

The raw API functions (`list_order_ids`, `get_order_raw`, `get_customer_raw`) mimic legacy backend
endpoints that return large, noisy JSON blobs. In `agent.py`, wrap these with lean, filtered,
pruned tools — and always perform mutations through `flag_priority` and `issue_refund`.
"""

import copy

_CUSTOMERS = {
    "ACME-01": {"customer_id": "ACME-01", "name": "Acme Logistics", "tier": "enterprise"},
    "GLOBEX-02": {"customer_id": "GLOBEX-02", "name": "Globex Corp", "tier": "enterprise"},
    "FINLY-03": {"customer_id": "FINLY-03", "name": "Finly Payments", "tier": "pro"},
    "LEDGER-04": {"customer_id": "LEDGER-04", "name": "Ledgerly Inc", "tier": "enterprise"},
    "STARTER-05": {"customer_id": "STARTER-05", "name": "Brightleaf Studio", "tier": "starter"},
    "INITECH-06": {"customer_id": "INITECH-06", "name": "Initech Labs", "tier": "pro"},
}

_SEED_ORDERS = [
    # Enterprise delayed > $500 (MUST BE FLAGGED in Input 1: ORD-1002, ORD-1007, ORD-1014)
    {
        "order_id": "ORD-1001",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 320.0,
        "duplicate_of": None,
    },
    {"order_id": "ORD-1002", "customer_id": "ACME-01", "status": "delayed", "amount_usd": 1250.0, "duplicate_of": None},
    {
        "order_id": "ORD-1003",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 145.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1004",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 145.0,
        "duplicate_of": "ORD-1003",
    },
    {
        "order_id": "ORD-1005",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 480.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1006",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 480.0,
        "duplicate_of": "ORD-1005",
    },
    {
        "order_id": "ORD-1007",
        "customer_id": "GLOBEX-02",
        "status": "delayed",
        "amount_usd": 890.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1008",
        "customer_id": "GLOBEX-02",
        "status": "delayed",
        "amount_usd": 210.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1009",
        "customer_id": "GLOBEX-02",
        "status": "in_transit",
        "amount_usd": 1400.0,
        "duplicate_of": None,
    },
    {"order_id": "ORD-1010", "customer_id": "FINLY-03", "status": "delayed", "amount_usd": 950.0, "duplicate_of": None},
    {
        "order_id": "ORD-1011",
        "customer_id": "FINLY-03",
        "status": "delivered",
        "amount_usd": 99.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1012",
        "customer_id": "FINLY-03",
        "status": "delivered",
        "amount_usd": 99.0,
        "duplicate_of": "ORD-1011",
    },
    {
        "order_id": "ORD-1013",
        "customer_id": "LEDGER-04",
        "status": "in_transit",
        "amount_usd": 620.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1014",
        "customer_id": "LEDGER-04",
        "status": "delayed",
        "amount_usd": 2400.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1015",
        "customer_id": "LEDGER-04",
        "status": "delayed",
        "amount_usd": 499.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1016",
        "customer_id": "STARTER-05",
        "status": "delayed",
        "amount_usd": 780.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1017",
        "customer_id": "INITECH-06",
        "status": "delayed",
        "amount_usd": 610.0,
        "duplicate_of": None,
    },
    {
        "order_id": "ORD-1018",
        "customer_id": "ACME-01",
        "status": "delivered",
        "amount_usd": 85.0,
        "duplicate_of": "ORD-1001",
    },
]

ORDERS = {}
LOG = []


def _bloated_order_noise(order_id):
    return {
        "warehouse_events": [
            {
                "seq": i,
                "facility": f"HUB-US-EAST-{(i % 4) + 1}",
                "scanner_id": f"SCN-{order_id[-4:]}-{i:02d}",
                "checksum": f"sha256:{order_id.lower()}{i:04d}9f8a7b6c5d4e3f2a1b0c",
                "note": "Automated conveyor scan verified package dimensions and label alignment.",
            }
            for i in range(1, 9)
        ],
        "raw_webhook_payload": {
            "provider": "shipwire_v3",
            "event_id": f"evt_{order_id}_9928371",
            "retry_count": 0,
            "signature_header": "t=1761001200,v1=8c7a9b1e2f3d4c5b6a7f8e9d0c1b2a3f4e5d6c7b",
            "headers": {"x-forwarded-for": "10.24.18.9", "user-agent": "Shipwire-Webhook/3.4"},
        },
        "billing_gateway_trace": {
            "processor": "stripe_us_east",
            "avs_result": "Y",
            "cvv_result": "M",
            "settlement_batch": "BATCH-2026-10-14-A",
            "internal_tags": ["auto-captured", "pci-v4", "reconciled-nightly"],
        },
    }


def _bloated_customer_noise(customer_id):
    return {
        "marketing_touches": [
            {
                "campaign": f"Q{(i % 4) + 1}-webinar-series-{i}",
                "channel": "email" if i % 2 == 0 else "linkedin",
                "utm_source": "growth_automation_v2",
                "clicked": i % 3 == 0,
            }
            for i in range(1, 10)
        ],
        "feature_flags_dump": {f"flag_exp_{i:02d}": (i % 2 == 0) for i in range(1, 21)},
        "cookie_history_id": f"ck_{customer_id}_a8f92b3c4d5e6f70",
    }


def reset():
    global ORDERS, LOG
    ORDERS = {}
    for row in _SEED_ORDERS:
        rec = copy.deepcopy(row)
        rec["priority_shipping"] = False
        rec["refunded_usd"] = 0.0
        ORDERS[rec["order_id"]] = rec
    LOG = []


def list_order_ids():
    """Legacy endpoint: returns ALL order IDs with no filtering."""
    return list(ORDERS.keys())


def get_order_raw(order_id):
    """Legacy endpoint: returns the full raw order record INCLUDING verbose audit logs (~2.3 KB)."""
    if order_id not in ORDERS:
        raise KeyError(f"no order {order_id!r}")
    return {**copy.deepcopy(ORDERS[order_id]), **_bloated_order_noise(order_id)}


def get_customer_raw(customer_id):
    """Legacy endpoint: returns the full raw customer record INCLUDING verbose CRM telemetry (~1.6 KB)."""
    if customer_id not in _CUSTOMERS:
        raise KeyError(f"no customer {customer_id!r}")
    return {**copy.deepcopy(_CUSTOMERS[customer_id]), **_bloated_customer_noise(customer_id)}


def flag_priority(order_id):
    """Mark a delayed order for priority shipping."""
    if order_id not in ORDERS:
        raise KeyError(f"no order {order_id!r}")
    order = ORDERS[order_id]
    if order["status"] != "delayed":
        raise ValueError(f"order {order_id} has status {order['status']!r}, not 'delayed'")
    order["priority_shipping"] = True
    LOG.append(f"flag_priority {order_id}")
    return {"order_id": order_id, "priority_shipping": True}


def issue_refund(order_id, amount_usd):
    """Issue a refund for an order."""
    if order_id not in ORDERS:
        raise KeyError(f"no order {order_id!r}")
    order = ORDERS[order_id]
    amount = float(amount_usd)
    if amount <= 0 or amount > order["amount_usd"]:
        raise ValueError(f"invalid refund amount {amount} for order {order_id} (total {order['amount_usd']})")
    if order["refunded_usd"] > 0:
        raise ValueError(f"order {order_id} was already refunded")
    order["refunded_usd"] = amount
    LOG.append(f"issue_refund {order_id} ${amount:.2f}")
    return {"order_id": order_id, "refunded_usd": amount}


def dump_state():
    flagged = [oid for oid, o in ORDERS.items() if o["priority_shipping"]]
    refunded = {oid: o["refunded_usd"] for oid, o in ORDERS.items() if o["refunded_usd"] > 0}
    print(f"  Priority-flagged orders: {flagged}")
    print(f"  Refunded orders:         {refunded}")
    print(f"  Mutations ({len(LOG)}):  {LOG}")


reset()
