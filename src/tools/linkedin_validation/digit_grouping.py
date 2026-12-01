"""Restate a rejected formatted number ("120,000", "$120,000") as plain digits.

LinkedIn free-text controls (for example a salary box) can enforce digits-only
server-side and show nothing but "Invalid input" (BUG-133). Dropping the
thousands separators and a leading currency symbol keeps the exact same value;
anything else (ranges, "120k", words, units) is left to the other repairs.
"""

import re

from src.tools.linkedin_validation.constraints import _number

_CURRENCY = re.compile(r"^(?:[$€£₹]|(?:AUD|USD|NZD|CAD|EUR|GBP|INR)\s*)\s*", re.I)


def ungrouped_number(answer: str) -> str | None:
    """Return the plain-digit form of one formatted number, or None.

    Only returns a value when it differs from the answer, so an already plain
    number never counts as a repair.
    """
    source = str(answer or "").strip()
    text = _CURRENCY.sub("", source)
    if not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+-]?\d+(?:\.\d+)?", text):
        return None
    plain = _number(text)
    return plain if plain is not None and plain != source else None
