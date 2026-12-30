"""Money in words, for the line under the amount payable.

Claim letters state the amount twice, in figures and in words, so a
typing slip in one of them shows up against the other.
"""

from __future__ import annotations

from decimal import Decimal

from .models import money

ONES = [
    "zero", "one", "two", "three", "four", "five", "six", "seven",
    "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
    "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
]
TENS = [
    "", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
    "eighty", "ninety",
]
SCALES = [(10**9, "billion"), (10**6, "million"), (10**3, "thousand")]


def _under_thousand(number: int) -> str:
    parts: list[str] = []
    hundreds, rest = divmod(number, 100)
    if hundreds:
        parts.append(f"{ONES[hundreds]} hundred")
    if rest:
        if rest < 20:
            parts.append(ONES[rest])
        else:
            tens, ones = divmod(rest, 10)
            word = TENS[tens]
            if ones:
                word = f"{word}-{ONES[ones]}"
            parts.append(word)
    return " ".join(parts)


def number_in_words(number: int) -> str:
    """Spell out a whole number from 0 to just under one trillion."""
    if number < 0:
        return f"minus {number_in_words(-number)}"
    if number >= 10**12:
        raise ValueError("number is too large to spell out")
    if number < 1000:
        return _under_thousand(number) or "zero"
    parts: list[str] = []
    remainder = number
    for scale, name in SCALES:
        chunk, remainder = divmod(remainder, scale)
        if chunk:
            parts.append(f"{_under_thousand(chunk)} {name}")
    if remainder:
        parts.append(_under_thousand(remainder))
    return " ".join(parts)


def money_in_words(amount: Decimal, currency: str = "Singapore dollars") -> str:
    """Spell out an amount, for example for the payable line of a letter."""
    amount = money(amount)
    sign = ""
    if amount < 0:
        sign = "minus "
        amount = -amount
    dollars = int(amount)
    cents = int((amount - dollars) * 100)
    text = f"{sign}{number_in_words(dollars)} {currency}"
    if cents:
        cent_word = "cent" if cents == 1 else "cents"
        text = f"{text} and {number_in_words(cents)} {cent_word}"
    return text[0].upper() + text[1:]
