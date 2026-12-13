"""Money helpers.

Amounts travel as rupee strings such as "100.00" and are computed in whole paise (int).
"""

import re
from decimal import Decimal

from app.exceptions import InvalidInput

# Rupees as plain ASCII digits with at most two decimal places: "100", "100.5", "100.50".
# This refuses signs, exponents, underscores, "nan", "inf" and stray text such as "1Rs00".
_RUPEES = re.compile(r"[0-9]+(?:\.[0-9]{1,2})?")
_AMOUNT_RULE = "amount must be rupees with at most two decimal places, such as '100.00'"


def parse_amount(value):
    """Return a positive amount in paise, or raise InvalidInput when it is not a valid rupee amount.

    A JSON number is read through its shortest decimal form,
    so 12.5 is accepted and 1e400 (infinity) is not.
    """
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise InvalidInput("amount must be a rupee string such as '100.00'")
    text = value.strip() if isinstance(value, str) else repr(value)
    if not _RUPEES.fullmatch(text):
        raise InvalidInput(_AMOUNT_RULE)
    paise = int(Decimal(text) * 100)
    if paise <= 0:
        raise InvalidInput("amount must be greater than zero")
    return paise


def format_paise(paise):
    """Render a non-negative amount of paise as rupees with two decimal places: 3400 -> "34.00"."""
    rupees, rest = divmod(paise, 100)
    return f"{rupees}.{rest:02d}"
