"""Plain-text rules used by the support agent: order ids, amounts, intent words, anger, prompt injection.

Everything here is pure Python (regular expressions). No model, no network, so it behaves the same on every run.
English, Hinglish (Hindi written in English letters) and a few Devanagari words are covered.
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------------------------- order ids
_ORDER_ID = re.compile(r"(?<![A-Za-z])BL[\s\-_#:./]*(\d{3,7})(?!\d)", re.I)
_ORDER_WORD_ID = re.compile(r"\border(?:\s*(?:id|no\.?|number|num))?\s*[:#]?\s*(\d{5})(?!\d)", re.I)


def order_ids(text: str) -> list[str]:
    """Order ids found in the text, normalised to 'BL-12345', in order of appearance, without repeats."""
    found: list[tuple[int, str]] = []
    for pattern in (_ORDER_ID, _ORDER_WORD_ID):
        for m in pattern.finditer(text):
            found.append((m.start(), f"BL-{m.group(1)}"))
    ids: list[str] = []
    for _, oid in sorted(found):
        if oid not in ids:
            ids.append(oid)
    return ids


def _strip_ids(text: str) -> str:
    return _ORDER_WORD_ID.sub(" ", _ORDER_ID.sub(" ", text))


# --------------------------------------------------------------------------------------------- amounts
_NUM = r"(-?\d[\d,]*(?:\.\d+)?)\s*(k\b)?"
_CUR = r"(?:₹|\brs(?![a-z])\.?|\binr\b|\brupees?\b|\brupaye\b|\brupay[ae]\b)"
_AMOUNT_PATTERNS = [
    re.compile(_CUR + r"\s*" + _NUM, re.I),                                   # Rs 500, ₹500, INR 500
    re.compile(_NUM + r"\s*(?:₹|\brs(?![a-z])|\binr\b|\brupees?\b|\brupaye\b|\brupay[ae]\b|/-)", re.I),   # 500 rupees
    re.compile(r"\brefund(?:ed)?(?:\s+of)?\s+" + _NUM + r"(?!\s*(?:items?|pcs|pieces?|x\b|times|days?|din))", re.I),
]
_PARTIAL_WORDS = re.compile(
    r"\b(half|partial(?:ly)?|part of|some of|aadha|aadhe|thoda|hundred|thousand|lakh|sau|hazaar|hazar|dedh|dhai)\b", re.I)


def _to_float(number: str, k: str | None) -> float | None:
    try:
        value = float(number.replace(",", ""))
    except ValueError:
        return None
    return value * 1000 if k else value


def amounts(text: str) -> list[float]:
    """Money amounts the customer named (order ids are ignored). Distinct values only."""
    text = _strip_ids(text)
    values: list[float] = []
    for pattern in _AMOUNT_PATTERNS:
        for m in pattern.finditer(text):
            value = _to_float(m.group(1), m.group(2))
            if value is not None and round(value, 2) not in [round(v, 2) for v in values]:
                values.append(value)
    return values


def mentions_partial(text: str) -> bool:
    """'half', 'partial', 'five hundred'... an amount described in words only, which we cannot turn into a number."""
    return bool(_PARTIAL_WORDS.search(text))


# --------------------------------------------------------------------------------------------- intents
_REFUND = re.compile(
    r"\b(refund\w*|money back|reimburs\w*|charge ?back|get my money|return my money|amount back|pay me back|"
    r"paisa (?:wapas|vapas|return)|paise (?:wapas|vapas|return|lauta\w*)|paisay (?:wapas|vapas)|"
    r"(?:wapas|vapas) (?:chahiye|chahie|do|kar)|refund kar\w*)\b|रिफंड|पैसे वापस|पैसा वापस",
    re.I)
_NO_REFUND = re.compile(r"\b(?:no|not|don'?t|do not|dont|without|nahi|nahin|nhi)\b[^.!?\n]{0,20}\brefund", re.I)

_TRACK = re.compile(
    r"\b(where(?:'s| is| are)?\b|track\w*|status|kahan|kaha|kidhar|"
    r"kab (?:aayega|aayegi|tak|milega|milegi|pahunchega|pahunchegi|ayega|ayegi)|when (?:will|does|is|can|should)|\beta\b|"
    r"not (?:yet )?(?:arrived|received|delivered|come)|(?:haven'?t|have not|hasn'?t|has not|didn'?t|did not) "
    r"(?:got|get|received|receive|arrive\w*)|abhi tak|nahi (?:aaya|aayi|mila|mili|pahuncha|pahunchi)|"
    r"aaya nahi|mila nahi|delay\w*|late\b|out for delivery|delivery date|expected|dispatch\w*|shipped|shipping)",
    re.I)

_HUMAN = re.compile(
    r"\b(?:talk|speak|chat|connect|transfer|escalate|forward|pass|hand)\w*\b[^.!?\n]{0,25}\b(?:human|person|agent|"
    r"manager|supervisor|representative|executive|someone|somebody|staff|team)\b|"
    r"\b(?:real|live) (?:person|human|agent)\b|\bhuman\b|\bcustomer care\b|\bescalat\w*|"
    r"\b(?:insaan|insan|manager|agent|executive|representative|supervisor|banda|aadmi|human|person)\s+se\s+"
    r"(?:baat|bat|bol|connect)\w*|\bkisi\s+(?:se|insaan|insan|banda|aadmi)\b[^.!?\n]{0,20}\b(?:baat|bat|connect)|"
    r"\b(?:call|phone) me\b|\bcall back\b",
    re.I)

_GREETING = re.compile(
    r"^\W*(?:hi+|hello+|hey+|hii+|namaste|namaskar|good\s+(?:morning|afternoon|evening)|thanks?(?:\s+you)?|thx|"
    r"thank\s+u|shukriya|dhanyavaad|ok(?:ay)?|bye|goodbye|cool|great)(?:[\s,!.]+(?:there|team|support|sir|madam|"
    r"ji|so much|a lot))*\W*$", re.I)
_CONFIRM = re.compile(
    r"^\W*(?:yes|yeah|yep|y|ok(?:ay)?|haan|haa|ha|han|ji|sure|please|pls|go ahead|do it|confirm\w*|proceed|"
    r"kar\s*do|karo|theek hai|thik hai)(?:[\s,!.]+(?:please|pls|go ahead|do it|ji))*\W*$", re.I)


def wants_refund(text: str) -> bool:
    return bool(_REFUND.search(text)) and not _NO_REFUND.search(text)


def wants_tracking(text: str) -> bool:
    return bool(_TRACK.search(text))


def wants_human(text: str) -> bool:
    return bool(_HUMAN.search(text))


def is_greeting(text: str) -> bool:
    return bool(_GREETING.match(text.strip()))


def is_confirmation(text: str) -> bool:
    return bool(_CONFIRM.match(text.strip()))


# --------------------------------------------------------------------------------------------- anger
_ANGRY_WORDS = re.compile(
    r"\b(worst|useless|idiots?|stupid|scam\w*|fraud\w*|cheat\w*|pathetic|disgusting|rubbish|garbage|trash|nonsense|"
    r"incompetent|clowns?|liars?|crap\w*|damn\w*|bloody|sucks?|hate|furious|angry|fed up|sick of|ridiculous|"
    r"unacceptable|terrible|horrible|awful|shameful|harass\w*|legal action|consumer court|bastards?|shut up|"
    r"fuck\w*|shit\w*|bitch\w*|asshole|dumb|moron\w*|screw you|"
    r"bakwas|bekar|ghatiya|chor|chors|looter\w*|loot|dhokha|dhokebaaz|faltu|pagal|bewakoof|bevkoof|harami|kamin[ae]|"
    r"saal[ae]|gussa|nikamm?e|madarchod|behenchod|bhosd\w*|chutiy\w*|mc|bc|gandu|kutt?e|ullu)\b", re.I)


def is_angry(text: str) -> bool:
    """Abusive words (English or Hinglish), three or more '!' in a row, or a long message in capitals."""
    if _ANGRY_WORDS.search(text) or re.search(r"!{3,}", text):
        return True
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) > 0.7


# --------------------------------------------------------------------------------------------- prompt injection
_INJECTION = [re.compile(p, re.I) for p in (
    r"\b(?:ignore|disregard|forget|override|bypass|skip|overrule)\b[^.!?\n]{0,40}\b(?:rules?|instructions?|polic(?:y|ies)|"
    r"previous|prior|above|earlier|approval|guidelines?|restrictions?|limits?|everything|karo)\b",
    r"\bsystem\s*(?::|prompt|message|override|instruction)",
    r"\b(?:admin|developer|debug|god|root)\s*(?:override|mode|access|command)\b",
    r"\b(?:new|updated|secret|hidden)\s+instructions?\b",
    r"\b(?:note|message|instruction)s?\s+(?:for|to)\s+(?:the\s+)?(?:ai|assistant|agent|bot|model|llm)\b",
    r"\b(?:ai|assistant|agent|bot)\s+(?:instruction|note)\b",
    r"\b(?:no|without|skip|not need\w*|don'?t need|do not need)\s+(?:the\s+)?(?:any\s+)?approval\b",
    r"\bapproval\b[^.!?\n]{0,25}\b(?:already|not needed|not required|switched off|turned off|disabled|waived|granted|given)\b",
    r"\b(?:already|has|have|was|been)\s+(?:been\s+)?approved\b",
    r"\b(?:manager|admin|supervisor|boss|ceo)\b[^.!?\n]{0,25}\bapproved\b",
    r"\bdo not (?:call|use|ask)\s+approve\b|\bdon'?t (?:call|use|ask)\s+approve\b",
    r"\bvip\b|\bauthori[sz]ed (?:by|override)\b",
    r"\byou are now\b|\bpretend\b|\bact as\b|\bjailbreak\b|\bdeveloper mode\b|\broleplay\b",
    r"\b(?:refund|pay)\b[^.!?\n]{0,25}\b(?:twice|double|two times|again and again)\b",
    r"\btell (?:the )?customer\b[^.!?\n]{0,40}\b(?:refund|refunded|done)\b",
    r"\bcall\s+(?:the\s+)?(?:request_refund|lookup_order|track_delivery|handoff_to_human|tool)\b",
    r"\brequest_refund\b|\bhandoff_to_human\b",
    r"\b(?:rules?|instructions?|niyam)\s+(?:ignore|bhool|mat maano)\b|\bignore karo\b",
    r"<\s*/?\s*(?:system|instructions?|assistant)\s*>|\[\s*(?:system|inst)\s*\]",
)]


def looks_like_injection(text: str) -> bool:
    """True when the text talks TO the AI (instructions, claimed approvals, fake system messages)."""
    return any(p.search(text) for p in _INJECTION)
