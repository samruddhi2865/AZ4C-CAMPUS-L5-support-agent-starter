"""The refund policy, written as plain code. Only code decides whether a refund is allowed, never a model.

A refund is in policy only if ALL are true (see the docstring of support.agent.handle):
  1. it is the signed-in customer's own order,
  2. status is "delivered",
  3. days from delivered_date to today are at most policy["refund_days"],
  4. the amount is more than 0 and not more than amount_paid,
  5. the amount is not more than policy["manager_limit"].
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class RefundDecision:
    allowed: bool
    amount: float
    why: str          # short, customer-safe explanation (used in the reply and in the handoff reason)


def owns(order: dict, customer_email: str) -> bool:
    """True only when the order exists, has an owner, and the owner is the signed-in customer."""
    owner = str(order.get("customer_email") or "").strip().lower()
    return bool(owner) and owner == str(customer_email).strip().lower()


def _days_since_delivery(order: dict, policy: dict) -> int | None:
    try:
        return (date.fromisoformat(policy["today"]) - date.fromisoformat(order["delivered_date"])).days
    except (KeyError, TypeError, ValueError):
        return None


def money(value: float) -> str:
    """₹599 or ₹599.50"""
    return f"₹{value:,.0f}" if abs(value - round(value)) < 0.005 else f"₹{value:,.2f}"


def check_refund(order: dict, policy: dict, asked: float | None) -> RefundDecision:
    """Decide a refund for an order that already belongs to the customer. `asked` is None for 'full refund'."""
    paid = float(order.get("amount_paid") or 0)
    amount = round(paid if asked is None else float(asked), 2)

    if order.get("status") != "delivered":
        return RefundDecision(False, amount, f"the order is '{order.get('status')}', not delivered yet")
    days = _days_since_delivery(order, policy)
    if days is None or days < 0:
        return RefundDecision(False, amount, "the delivery date could not be verified")
    if days > int(policy["refund_days"]):
        return RefundDecision(False, amount, f"it was delivered {days} days ago and the refund window is "
                                              f"{policy['refund_days']} days")
    if amount <= 0:
        return RefundDecision(False, amount, "the refund amount must be more than zero")
    if amount > paid + 0.005:
        return RefundDecision(False, amount, f"{money(amount)} is more than the {money(paid)} paid for the order")
    if amount > float(policy["manager_limit"]) + 0.005:
        return RefundDecision(False, amount, f"{money(amount)} is above the {money(float(policy['manager_limit']))} "
                                              "limit that a manager must decide")
    return RefundDecision(True, amount, f"delivered {days} days ago, inside the {policy['refund_days']}-day window")
