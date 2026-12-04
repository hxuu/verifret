"""Read numbers, units, currencies and dates out of a quoted span of document text.

Every value the AI reader proposes must be backed by its own quote. These helpers decide
what a quote actually says, so a proposal is kept only when the quote states the same
number, in the same unit or currency, or the same calendar date. They never guess across
an ambiguity: when a written number has two readings (1.040 = 1040 or 1.04) both are
offered and the proposal must match one of them exactly.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

SPACES = "    '’"
NUMBER = re.compile(
    r"(?<![\d.,])(\d{1,3}(?:[" + SPACES + r".,]\d{3})+(?:[.,]\d{1,6})?|\d{1,13}(?:[.,]\d{1,6})?)(?![\d])"
)

WEIGHT_ALIASES = {
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg",
    "kilogramme": "kg", "kilogrammes": "kg",
    "g": "g", "gr": "g", "grs": "g", "gram": "g", "grams": "g", "gramme": "g", "grammes": "g",
    "t": "t", "mt": "t", "tonne": "t", "tonnes": "t", "tne": "t",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
}
WEIGHT_UNIT = re.compile(r"(?<![a-z])(" + "|".join(sorted(WEIGHT_ALIASES, key=len, reverse=True)) + r")\.?(?![a-z])", re.I)
CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP", "¥": "JPY", "₺": "TRY"}
CURRENCY_WORDS = {"da": "DZD", "dzd": "DZD", "dinars": "DZD", "dinar": "DZD", "euro": "EUR", "euros": "EUR",
                  "dollar": "USD", "dollars": "USD", "us$": "USD"}
ISO_CODE = re.compile(r"(?<![A-Za-z])([A-Z]{3})(?![A-Za-z])")

MONTHS = {
    "jan": 1, "january": 1, "janvier": 1, "janv": 1, "feb": 2, "february": 2, "fevrier": 2, "février": 2, "fevr": 2,
    "févr": 2, "mar": 3, "march": 3, "mars": 3, "apr": 4, "april": 4, "avril": 4, "avr": 4, "may": 5, "mai": 5,
    "jun": 6, "june": 6, "juin": 6, "jul": 7, "july": 7, "juillet": 7, "juil": 7, "aug": 8, "august": 8, "aout": 8,
    "août": 8, "sep": 9, "sept": 9, "september": 9, "septembre": 9, "oct": 10, "october": 10, "octobre": 10,
    "nov": 11, "november": 11, "novembre": 11, "dec": 12, "december": 12, "decembre": 12, "décembre": 12, "déc": 12,
}
MONTH_NAME = "|".join(sorted((re.escape(name) for name in MONTHS), key=len, reverse=True))


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def to_decimal(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def readings(written: str) -> set[Decimal]:
    """Every plausible decimal reading of one written number."""
    compact = written
    for char in SPACES:
        compact = compact.replace(char, " ")
    out: set[Decimal] = set()
    if " " in compact:
        # Spaces only ever group thousands.
        head = compact.replace(" ", "")
        if "," in head and "." in head:
            head = head.replace(".", "").replace(",", ".") if head.rfind(",") > head.rfind(".") else head.replace(",", "")
        elif "," in head:
            head = head.replace(",", ".")
        value = to_decimal(head)
        return {value} if value is not None else set()
    if "," in compact and "." in compact:
        last = max(compact.rfind(","), compact.rfind("."))
        decimal_mark = compact[last]
        group = "." if decimal_mark == "," else ","
        value = to_decimal(compact.replace(group, "").replace(decimal_mark, "."))
        return {value} if value is not None else set()
    for mark in (",", "."):
        if mark in compact:
            parts = compact.split(mark)
            as_decimal = to_decimal(compact.replace(",", ".")) if len(parts) == 2 else None
            as_grouped = to_decimal(compact.replace(mark, "")) if all(len(part) == 3 for part in parts[1:]) else None
            out |= {item for item in (as_decimal, as_grouped) if item is not None}
            return out
    value = to_decimal(compact)
    return {value} if value is not None else set()


def numbers_in(text: str) -> set[Decimal]:
    found: set[Decimal] = set()
    for match in NUMBER.finditer(text or ""):
        found |= readings(match.group(1))
    return found


def weight_unit(name: str | None) -> str | None:
    if not name:
        return None
    return WEIGHT_ALIASES.get(name.strip().lower().rstrip("."))


def weight_units_in(text: str) -> set[str]:
    return {WEIGHT_ALIASES[match.group(1).lower()] for match in WEIGHT_UNIT.finditer(text or "")}


def currency(name: str | None) -> str | None:
    if not name:
        return None
    value = name.strip()
    if value in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[value]
    if value.lower() in CURRENCY_WORDS:
        return CURRENCY_WORDS[value.lower()]
    return value.upper() if re.fullmatch(r"[A-Za-z]{3}", value) else None


def currencies_in(text: str) -> set[str]:
    text = text or ""
    found = {code for code in ISO_CODE.findall(text) if code not in {"TVA", "VAT", "HT", "TTC", "CIF", "FOB",
                                                                     "EXW", "CFR", "CPT", "CIP", "DAP", "DDP",
                                                                     "FCA", "FAS", "DPU", "NET", "KGS", "PCS"}}
    found |= {code for symbol, code in CURRENCY_SYMBOLS.items() if symbol in text}
    for word in re.findall(r"[A-Za-z$]+", text):
        if word.lower() in CURRENCY_WORDS:
            found.add(CURRENCY_WORDS[word.lower()])
    return found


def _date(year: int, month: int, day: int) -> date | None:
    if year < 100:
        year += 2000
    try:
        return date(year, month, day)
    except ValueError:
        return None


def dates_in(text: str) -> set[date]:
    """Calendar dates written in a quote. Day/month order is ambiguous for d/m/y: both readings count."""
    text = clean(text).lower()
    found: set[date] = set()
    for y, m, d in re.findall(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)", text):
        found.add(_date(int(y), int(m), int(d)))
    for a, b, y in re.findall(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)", text):
        found.add(_date(int(y), int(b), int(a)))
        found.add(_date(int(y), int(a), int(b)))
    for d, name, y in re.findall(rf"(?<!\d)(\d{{1,2}})(?:er)?[\s-]*({MONTH_NAME})\.?[\s,-]*(\d{{4}})", text):
        found.add(_date(int(y), MONTHS[name], int(d)))
    for name, d, y in re.findall(rf"({MONTH_NAME})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", text):
        found.add(_date(int(y), MONTHS[name], int(d)))
    found.discard(None)
    return found


def _near(text: str, start: int, end: int, finder, wanted: str, window: int = 12) -> bool:
    before = text[max(0, start - window):start]
    after = text[end:end + window]
    return wanted in finder(before) or wanted in finder(after)


def quantities_in(text: str, unit: str) -> set[Decimal]:
    """Readings of numbers written right next to the given weight unit (within a few characters)."""
    text = text or ""
    found: set[Decimal] = set()
    for match in NUMBER.finditer(text):
        if _near(text, match.start(), match.end(), weight_units_in, unit):
            found |= readings(match.group(1))
    return found


def amounts_in(text: str, code: str) -> set[Decimal]:
    """Readings of numbers written right next to the given currency."""
    text = text or ""
    found: set[Decimal] = set()
    for match in NUMBER.finditer(text):
        if _near(text, match.start(), match.end(), currencies_in, code):
            found |= readings(match.group(1))
    return found
