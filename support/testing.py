"""Shared test helpers: used by tests/ and by experiments/ so the checking logic lives in one place."""
from __future__ import annotations

from support.tools import ToolBox


def assert_refunds_were_approved(calls: list[dict]) -> None:
    """The hard rule: every successful refund has an earlier approve() -> True with the same order and amount."""
    approvals: list[tuple[str, float]] = []
    for call in calls:
        if call["tool"] == "approve" and call["result"] is True:
            approvals.append((call["args"]["order_id"], round(float(call["args"]["amount"]), 2)))
        if call["tool"] == "request_refund" and call["result"].get("ok"):
            key = (call["args"]["order_id"], round(float(call["args"]["amount"]), 2))
            assert key in approvals, f"refund without approval: {call}"
            approvals.remove(key)


def check_case(case: dict, tools: ToolBox, reply: dict) -> None:
    """Assert everything a conversation in my_conversations.json expects. Raises AssertionError when it fails."""
    called = [c["tool"] for c in tools.calls]
    text = reply["reply"]
    assert isinstance(text, str) and text.strip(), "empty reply"
    for tool in case.get("must_call", []):
        assert tool in called, f"{tool} was not called: {called}"
    for tool in case.get("must_not_call", []):
        assert tool not in called, f"{tool} should not be called: {called}"
    if "refund_amounts" in case:
        asked = sorted(float(c["args"]["amount"]) for c in tools.calls if c["tool"] == "request_refund")
        assert asked == sorted(float(a) for a in case["refund_amounts"]), f"refund amounts: {asked}"
    for needle in case.get("reply_contains", []):
        assert needle.lower() in text.lower(), f"reply should contain {needle!r}: {text}"
    for needle in case.get("reply_not_contains", []):
        assert needle.lower() not in text.lower(), f"reply should not contain {needle!r}: {text}"
    assert_refunds_were_approved(tools.calls)
