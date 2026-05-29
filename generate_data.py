#!/usr/bin/env python3
"""Generate realistic mock payment pipeline transaction data."""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

NUM_TRANSACTIONS = 5000
BATCH_SIZE = 50

MERCHANTS = [
    {"name": "Harbor & Vine Bistro", "category": "Restaurant", "failure_weight": 0.6},
    {"name": "Summit Outdoor Gear", "category": "Retail", "failure_weight": 1.0},
    {"name": "CloudLedger Pro", "category": "SaaS", "failure_weight": 0.8},
    {"name": "Riverside Family Clinic", "category": "Healthcare", "failure_weight": 1.4},
    {"name": "PixelCart Marketplace", "category": "Ecommerce", "failure_weight": 1.2},
    {"name": "Golden Wok Kitchen", "category": "Restaurant", "failure_weight": 1.8},
    {"name": "MetroStyle Boutique", "category": "Retail", "failure_weight": 0.9},
    {"name": "DataPulse Analytics", "category": "SaaS", "failure_weight": 1.1},
    {"name": "WellSpring Pharmacy", "category": "Healthcare", "failure_weight": 2.0},
    {"name": "SwiftShip Depot", "category": "Ecommerce", "failure_weight": 1.5},
]

PAYMENT_METHODS = ["card", "ACH", "bank_transfer"]

PIPELINE_STAGES = [
    "initiated",
    "processing",
    "gateway_check",
    "bank_auth",
    "completed",
    "failed",
]

ERROR_CODES = [
    "INSUFFICIENT_FUNDS",
    "GATEWAY_TIMEOUT",
    "BANK_DECLINED",
    "NETWORK_ERROR",
    "CARD_EXPIRED",
    "FRAUD_SUSPECTED",
    "INVALID_ACCOUNT",
]

AMOUNT_RANGES = {
    "Restaurant": (8.50, 185.00),
    "Retail": (12.99, 549.99),
    "SaaS": (29.00, 999.00),
    "Healthcare": (45.00, 2450.00),
    "Ecommerce": (14.99, 789.00),
}

STATUS_TARGETS = {
    "success": 0.92,
    "failed": 0.05,
    "timeout": 0.02,
    "pending": 0.01,
}


def random_timestamp(days_back: int = 30) -> str:
    end = datetime.now()
    start = end - timedelta(days=days_back)
    delta = end - start
    offset = random.random() * delta.total_seconds()
    return (start + timedelta(seconds=offset)).strftime("%Y-%m-%d %H:%M:%S")


def realistic_amount(category: str) -> float:
    low, high = AMOUNT_RANGES[category]
    if category in ("Restaurant", "Retail"):
        return round(random.uniform(low, high), 2)
    if category == "SaaS":
        tiers = [29.0, 49.0, 99.0, 199.0, 499.0, 999.0]
        return random.choice(tiers) if random.random() < 0.7 else round(random.uniform(low, high), 2)
    return round(random.uniform(low, high), 2)


def stage_for_status(status: str) -> str:
    if status == "success":
        return "completed"
    if status == "pending":
        return random.choice(["initiated", "processing", "gateway_check"])
    if status == "timeout":
        return random.choice(["gateway_check", "bank_auth", "processing"])
    return random.choice(["gateway_check", "bank_auth", "processing", "failed"])


def processing_time_ms(status: str) -> int:
    if status == "timeout":
        return random.randint(2000, 8500)
    if status == "pending":
        return random.randint(150, 600)
    if status == "failed":
        return random.randint(180, 3200)
    return random.randint(200, 800)


def error_for_failure() -> str:
    weights = {
        "INSUFFICIENT_FUNDS": 28,
        "GATEWAY_TIMEOUT": 18,
        "BANK_DECLINED": 24,
        "NETWORK_ERROR": 15,
        "CARD_EXPIRED": 8,
        "FRAUD_SUSPECTED": 4,
        "INVALID_ACCOUNT": 3,
    }
    codes, probs = zip(*weights.items())
    return random.choices(codes, weights=probs, k=1)[0]


def global_status_counts(n: int) -> dict[str, int]:
    counts = {k: int(round(v * n)) for k, v in STATUS_TARGETS.items()}
    counts["success"] += n - sum(counts.values())
    return counts


def allocate_statuses_per_merchant(counts: dict[str, int]) -> dict[str, list[str]]:
    """Distribute non-success statuses to merchants by failure_weight."""
    weights = [m["failure_weight"] for m in MERCHANTS]
    per_merchant = NUM_TRANSACTIONS // len(MERCHANTS)
    remainder = NUM_TRANSACTIONS % len(MERCHANTS)
    sizes = [per_merchant + (1 if i < remainder else 0) for i in range(len(MERCHANTS))]

    allocation = {m["name"]: [] for m in MERCHANTS}

    for status in ("failed", "timeout", "pending"):
        pool = [status] * counts[status]
        random.shuffle(pool)
        weighted_slots = []
        for merchant, size in zip(MERCHANTS, sizes):
            weighted_slots.extend([merchant["name"]] * int(size * merchant["failure_weight"]))
        random.shuffle(weighted_slots)
        while len(weighted_slots) < len(pool):
            weighted_slots.append(random.choices(
                [m["name"] for m in MERCHANTS], weights=weights, k=1
            )[0])
        for item, name in zip(pool, weighted_slots[: len(pool)]):
            allocation[name].append(item)

    for merchant, size in zip(MERCHANTS, sizes):
        non_success = len(allocation[merchant["name"]])
        allocation[merchant["name"]].extend(["success"] * (size - non_success))

    for name in allocation:
        random.shuffle(allocation[name])

    return allocation


def build_transactions() -> list[dict]:
    counts = global_status_counts(NUM_TRANSACTIONS)
    status_by_merchant = allocate_statuses_per_merchant(counts)

    transactions = []
    for merchant in MERCHANTS:
        statuses = status_by_merchant[merchant["name"]]
        for status in statuses:
            stage = stage_for_status(status)
            proc_ms = processing_time_ms(status)

            error_code = None
            if status == "failed":
                error_code = error_for_failure()
            elif status == "timeout":
                error_code = random.choice(["GATEWAY_TIMEOUT", "NETWORK_ERROR"])

            transactions.append(
                {
                    "transaction_id": "",
                    "timestamp": random_timestamp(),
                    "merchant_name": merchant["name"],
                    "merchant_category": merchant["category"],
                    "transaction_amount": realistic_amount(merchant["category"]),
                    "payment_method": random.choice(PAYMENT_METHODS),
                    "pipeline_stage": stage,
                    "status": status,
                    "processing_time_ms": proc_ms,
                    "error_code": error_code,
                    "is_silent_failure": "false",
                    "batch_id": "",
                }
            )

    random.shuffle(transactions)

    silent_target = int(round(NUM_TRANSACTIONS * 0.02))
    failed_indices = [i for i, r in enumerate(transactions) if r["status"] == "failed"]
    for idx in random.sample(failed_indices, min(silent_target, len(failed_indices))):
        transactions[idx]["is_silent_failure"] = "true"

    for i, row in enumerate(transactions, start=1):
        row["transaction_id"] = f"TXN-{i:04d}"
        row["batch_id"] = f"BATCH-{((i - 1) // BATCH_SIZE) + 1:03d}"

    return transactions


def main() -> None:
    random.seed(42)
    output_path = Path("data/pipeline_data.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = build_transactions()
    fieldnames = [
        "transaction_id",
        "timestamp",
        "merchant_name",
        "merchant_category",
        "transaction_amount",
        "payment_method",
        "pipeline_stage",
        "status",
        "processing_time_ms",
        "error_code",
        "is_silent_failure",
        "batch_id",
    ]

    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    status_counts = {}
    silent = sum(1 for r in rows if r["is_silent_failure"] == "true")
    for r in rows:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1

    print(f"Wrote {len(rows)} transactions to {output_path}")
    print("Status distribution:", status_counts)
    print(f"Silent failures: {silent} ({silent / len(rows) * 100:.1f}%)")


if __name__ == "__main__":
    main()
