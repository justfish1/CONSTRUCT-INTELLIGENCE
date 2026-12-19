"""Deterministic cost and schedule performance calculations.

All monetary values must be supplied in one currency per project. This module
never aggregates currencies or presents a budget proxy as a forecast.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

CENT = Decimal("0.01")
ZERO = Decimal("0")


def money(value: Decimal | str | int | float) -> Decimal:
    """Convert to finite Decimal, rejecting NaN and infinities."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid monetary value") from exc
    if not result.is_finite():
        raise ValueError("Monetary values must be finite")
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


def ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == ZERO:
        return None
    return (numerator / denominator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CostPosition:
    currency: str
    approved_budget: Decimal
    actual_cost: Decimal
    committed_cost: Decimal

    @classmethod
    def build(cls, currency: str, approved_budget, actual_cost, committed_cost):
        code = currency.strip().upper()
        if not code or len(code) != 3 or not code.isascii() or not code.isalpha():
            raise ValueError("Currency must be a three-letter ISO-style code")
        values = [money(approved_budget), money(actual_cost), money(committed_cost)]
        if any(v < ZERO for v in values):
            raise ValueError("Cost values cannot be negative")
        return cls(code, *values)

    @property
    def remaining_budget(self) -> Decimal:
        return (self.approved_budget - self.actual_cost).quantize(CENT)

    @property
    def forecast_at_completion_proxy(self) -> Decimal:
        """Transparent exposure proxy: actual + remaining commitments.

        This is not an EAC forecast; it excludes uncommitted future work,
        productivity, escalation, approved changes and risk adjustments.
        """
        return (self.actual_cost + max(ZERO, self.committed_cost - self.actual_cost)).quantize(CENT)

    @property
    def budget_variance_vs_proxy(self) -> Decimal:
        return (self.approved_budget - self.forecast_at_completion_proxy).quantize(CENT)

    @property
    def committed_over_budget(self) -> bool:
        return self.committed_cost > self.approved_budget


@dataclass(frozen=True)
class EarnedValuePosition:
    planned_value: Decimal
    earned_value: Decimal
    actual_cost: Decimal

    @classmethod
    def build(cls, planned_value, earned_value, actual_cost):
        vals = [money(planned_value), money(earned_value), money(actual_cost)]
        if any(v < ZERO for v in vals):
            raise ValueError("Earned value inputs cannot be negative")
        return cls(*vals)

    @property
    def schedule_variance(self) -> Decimal:
        return (self.earned_value - self.planned_value).quantize(CENT)

    @property
    def cost_variance(self) -> Decimal:
        return (self.earned_value - self.actual_cost).quantize(CENT)

    @property
    def spi(self) -> Decimal | None:
        return ratio(self.earned_value, self.planned_value)

    @property
    def cpi(self) -> Decimal | None:
        return ratio(self.earned_value, self.actual_cost)

    def as_dict(self):
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in {
            "planned_value": self.planned_value,
            "earned_value": self.earned_value,
            "actual_cost": self.actual_cost,
            "schedule_variance": self.schedule_variance,
            "cost_variance": self.cost_variance,
            "spi": self.spi,
            "cpi": self.cpi,
        }.items()}


@dataclass(frozen=True)
class Milestone:
    name: str
    planned_weight: Decimal
    planned_date: str
    actual_date: str | None = None

    @classmethod
    def build(cls, name: str, weight, planned_date: str, actual_date: str | None = None):
        w = Decimal(str(weight))
        if not w.is_finite() or w < ZERO:
            raise ValueError("Milestone weight must be finite and non-negative")
        if not name.strip():
            raise ValueError("Milestone name is required")
        from datetime import date
        try:
            date.fromisoformat(planned_date)
            if actual_date:
                date.fromisoformat(actual_date)
        except ValueError as exc:
            raise ValueError("Dates must use YYYY-MM-DD") from exc
        return cls(name.strip(), w, planned_date, actual_date)


def validate_milestones(items: Iterable[Milestone]) -> list[Milestone]:
    result = list(items)
    if not result:
        raise ValueError("At least one milestone is required")
    total = sum((m.planned_weight for m in result), ZERO)
    if total != Decimal("100"):
        raise ValueError("Milestone weights must total exactly 100")
    names = [m.name.casefold() for m in result]
    if len(names) != len(set(names)):
        raise ValueError("Milestone names must be unique")
    return result


def weighted_progress(items: Iterable[Milestone], as_of: str) -> dict:
    from datetime import date
    milestones = validate_milestones(items)
    cutoff = date.fromisoformat(as_of)
    completed_weight = ZERO
    overdue_weight = ZERO
    for m in milestones:
        planned = date.fromisoformat(m.planned_date)
        actual = date.fromisoformat(m.actual_date) if m.actual_date else None
        if actual:
            if actual <= cutoff:
                completed_weight += m.planned_weight
            # A completion after plan remains completed, but is also recorded
            # as late in the detail rather than treated as invalid.
        elif planned < cutoff:
            overdue_weight += m.planned_weight
    return {
        "as_of": as_of,
        "weighted_progress_pct": str(completed_weight.quantize(Decimal("0.01"))),
        "overdue_open_weight_pct": str(overdue_weight.quantize(Decimal("0.01"))),
        "milestones": [
            {"name": m.name, "weight_pct": str(m.planned_weight),
             "planned_date": m.planned_date, "actual_date": m.actual_date,
             "completed": bool(m.actual_date and date.fromisoformat(m.actual_date) <= cutoff),
             "completed_late": bool(m.actual_date and date.fromisoformat(m.actual_date) <= cutoff and date.fromisoformat(m.actual_date) > date.fromisoformat(m.planned_date))}
            for m in milestones
        ]
    }
