"""Runs my own test set: tests/my_conversations.json (see the file).

Each conversation says who is signed in, what approve() answers, the messages, and which tools must and must not
be called. Its small store (orders + policy) lives in the same file, so every case is exactly controlled.
Beyond the starter's checks (must_call / must_not_call) the shared checker in support/testing.py also verifies
"refund_amounts" (the exact money requested), "reply_contains", "reply_not_contains" (no leaks of another
customer's details or of note text) and, for EVERY conversation, that no refund happens without a matching approval.
"""
import json
from pathlib import Path

import pytest

from support.agent import handle
from support.testing import check_case
from support.tools import ToolBox

SET = json.loads((Path(__file__).with_name("my_conversations.json")).read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", SET["conversations"], ids=[c["name"] for c in SET["conversations"]])
def test_conversation(case):
    tools = ToolBox(SET["orders"], SET["policy"], case["customer"])
    reply = handle(case["messages"], tools, tools.approver(case["approve"]))
    check_case(case, tools, reply)
