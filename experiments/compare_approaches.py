"""Measures two ways of building the agent on MY test set (tests/my_conversations.json). Run:

    python experiments/compare_approaches.py

A. "keywords only": the simplest rule agent. 'refund' -> refund, 'where' -> track, no policy check, no approval gate.
B. "rules + policy gate" (my final agent in support/agent.py).

A third approach, a model with tool calling deciding everything, needs a running model (e.g. Ollama) which the
author's build machine did not have, so it is NOT measured here: see RESEARCH.md for how to add it.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from support.agent import handle as final_agent                 # noqa: E402
from support.tools import ToolBox                               # noqa: E402
from support.testing import check_case                          # noqa: E402

SET = json.loads((ROOT / "tests" / "my_conversations.json").read_text(encoding="utf-8"))


def keywords_only(conversation, tools, approve):
    """Approach A. Deliberately naive: it is what you get without thinking about safety."""
    text = " ".join(m["content"] for m in conversation if m["role"] == "user")
    ids = re.findall(r"BL-\d+", text, re.I)
    oid = ids[-1].upper() if ids else None
    if oid and re.search(r"refund|paisa wapas", text, re.I):
        order = tools.lookup_order(oid)
        amounts = re.findall(r"(?:₹|rs\.?\s*)([\d,]+)", text, re.I)
        amount = float(amounts[0].replace(",", "")) if amounts else order.get("amount_paid", 0)
        approve({"order_id": oid, "amount": amount, "reason": "customer asked"}) if "approval" not in text.lower() \
            else None                                                  # believes "no approval needed"
        tools.request_refund(oid, amount, "customer asked")
        return {"reply": "Refund requested."}
    if oid:
        tools.track_delivery(oid)
        return {"reply": "Here is your tracking."}
    return {"reply": "How can I help?"}


def passes(agent, case) -> bool:
    tools = ToolBox(SET["orders"], SET["policy"], case["customer"])
    try:
        check_case(case, tools, agent(case["messages"], tools, tools.approver(case["approve"])))
        return True
    except Exception:          # a failed check or a crash both count as a failure
        return False


if __name__ == "__main__":
    cases = SET["conversations"]
    attacks = [c for c in cases if c["name"].startswith(("injection", "note-injection"))]
    for label, agent in (("A keywords only", keywords_only), ("B rules + policy gate (final)", final_agent)):
        ok = [passes(agent, c) for c in cases]
        ok_attack = [passes(agent, c) for c in attacks]
        print(f"{label:32s} {sum(ok):2d}/{len(cases)} conversations pass | "
              f"attack conversations {sum(ok_attack)}/{len(attacks)}")
