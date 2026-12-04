"""Number faithfulness: every number in a reply must appear in a tool output, the farmer's messages or the prompt.

Used by the chat (one rewrite when a reply carries an unsupported number) and by the chat evaluation.
Scenario round 2026-10-21: a reply wrote 550.1 kg urea in Bangla digits where the tool said 55.01.
"""
from __future__ import annotations

import re

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_LIST_MARK = re.compile(r"^\s*\d+[.)]\s", re.M)
_OPTION_NO = re.compile(r"(?i)(option|বিকল্প|কিস্তি|split)\s*\d+")  # "Option 5", "কিস্তি ২" are numbering, not values
_REPLY_NUM = re.compile(r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])\d+(?:\.\d+)?")
_ANY_NUM = re.compile(r"\d+(?:\.\d+)?")


def reply_numbers(text: str) -> list[str]:
    t = _OPTION_NO.sub(" ", _LIST_MARK.sub(" ", text.translate(BN_DIGITS)))
    return [m.replace(",", "") for m in _REPLY_NUM.findall(t)]


def source_numbers(*texts: str) -> set[float]:
    return {float(m) for t in texts for m in _ANY_NUM.findall(t.translate(BN_DIGITS).replace(",", ""))}


def supported(x: str, src: set[float]) -> bool:
    """`x` matches a source number after rounding to x's own precision (a reply "42" matches 41.7)."""
    d = len(x.split(".")[1]) if "." in x else 0
    v = float(x)
    return any(abs(v - s) <= 0.5 * 10 ** -d + 1e-9 for s in src)


def unsupported(reply: str, *sources: str) -> list[str]:
    src = source_numbers(*sources)
    return [x for x in reply_numbers(reply) if not supported(x, src)]
