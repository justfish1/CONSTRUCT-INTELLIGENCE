"""Currency-safe portfolio aggregation."""
from collections import defaultdict
from decimal import Decimal
from .evm import CostPosition


def aggregate_cost_positions(positions: list[CostPosition]) -> dict:
    buckets = defaultdict(lambda: {"projects": 0, "approved_budget": Decimal("0.00"),
                                   "actual_cost": Decimal("0.00"), "committed_cost": Decimal("0.00")})
    for p in positions:
        b = buckets[p.currency]
        b["projects"] += 1
        b["approved_budget"] += p.approved_budget
        b["actual_cost"] += p.actual_cost
        b["committed_cost"] += p.committed_cost
    return {currency: {k: str(v) if isinstance(v, Decimal) else v for k, v in values.items()}
            for currency, values in sorted(buckets.items())}
